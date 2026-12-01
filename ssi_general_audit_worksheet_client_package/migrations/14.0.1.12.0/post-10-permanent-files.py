# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

import logging

from openupgradelib import openupgrade

_logger = logging.getLogger(__name__)

# States whose Permanent File list must not change any more.
_ARCHIVED_STATES = ("confirm", "done")


@openupgrade.migrate()
def migrate(env, version):
    """Move the attachments of Permanent File lines to the repositories.

    Only lines with a master item of type Permanent File that are not linked
    to a repository yet are processed, so running the script again changes
    nothing.  For every company, client and master item one file is created
    per attachment content, with a copy of the attachment; the original
    stays on the line.

    A file is valid from the start of the first audit period that holds it.
    When its last period ends before the end of the latest completed
    worksheet with attachments, it is valid until that last period.  It is
    verified when it was ever on a completed line of a done worksheet, else
    it is a draft.

    The lines of worksheets waiting for approval or done get a snapshot of
    their own files and keep their completion.  The completion of the other
    lines is computed from the repository.

    :param env: the migration environment
    :param str version: version being migrated to (unused)
    """
    # Everything is read before the first ORM write, which may recompute
    # the stored completion of the lines.
    lines = _read_old_lines(env.cr)
    if not lines:
        _logger.info("No Permanent File lines to move to the repositories.")
        return
    links = _read_attachment_links(env.cr, [line["id"] for line in lines])
    attachments = env["ir.attachment"].browse(
        sorted({attachment_id for ids in links.values() for attachment_id in ids})
    )
    keys = {attachment.id: _content_key(attachment) for attachment in attachments}

    groups = {}
    for line in lines:
        key = (line["company_id"], line["partner_id"], line["data_collection_id"])
        groups.setdefault(key, []).append(line)

    live_ids = []
    created = 0
    for (company_id, partner_id, master_id), group in groups.items():
        repository = env["client_permanent_file"]._get_or_create(
            env["res.partner"].browse(partner_id),
            env["general_audit_data_collection"].browse(master_id),
            env["res.company"].browse(company_id),
        )
        files = _group_files(group, links, keys)
        reference = _get_reference_date(group, links)
        items = {}
        for content_key, usage in files.items():
            item = _find_item(repository, content_key)
            if not item:
                item = _create_item(env, repository, usage, reference)
                created += 1
            items[content_key] = item.id
        for line in group:
            record = env["general_audit_ws_f5a3cee.permanent"].browse(line["id"])
            vals = {"permanent_file_id": repository.id}
            if line["state"] in _ARCHIVED_STATES:
                item_ids = sorted(
                    {items[keys[att_id]] for att_id in links.get(line["id"], [])}
                )
                vals.update(
                    {
                        "snapshot_item_ids": [(6, 0, item_ids)],
                        "snapshot_taken": True,
                        "snapshot_complete_ok": line["complete_ok"],
                    }
                )
            else:
                live_ids.append(line["id"])
            record._system_write(vals)
    _recompute_completion(env, live_ids)
    env["base"].flush()
    _logger.info(
        "Permanent File: %s lines linked to %s repositories, %s files created.",
        len(lines),
        len(groups),
        created,
    )


def _read_old_lines(cr):
    """Read the Permanent File lines that have no repository yet.

    :param cr: the database cursor
    :return: one dict per line, oldest audit period first
    :rtype: list
    """
    openupgrade.logged_query(
        cr,
        """
        SELECT
            p.id, p.data_collection_id, COALESCE(p.complete_ok, FALSE)
            AS complete_ok, w.state, a.company_id, a.partner_id,
            a.date_start, a.date_end
        FROM general_audit_ws_f5a3cee_permanent AS p
        JOIN general_audit_data_collection AS m ON m.id = p.data_collection_id
        JOIN general_audit_ws_f5a3cee AS w ON w.id = p.worksheet_id
        JOIN general_audit_worksheet AS g ON g.id = w.worksheet_id
        JOIN general_audit AS a ON a.id = g.general_audit_id
        WHERE m.type = 'permanent_file'
        AND p.permanent_file_id IS NULL
        AND a.partner_id IS NOT NULL
        AND a.company_id IS NOT NULL
        ORDER BY a.date_start, a.date_end, w.id, p.id
        """,
    )
    return cr.dictfetchall()


def _read_attachment_links(cr, line_ids):
    """Read the attachments of the given lines.

    :param cr: the database cursor
    :param list line_ids: ids of Permanent File lines
    :return: attachment ids per line id
    :rtype: dict
    """
    openupgrade.logged_query(
        cr,
        """
        SELECT f5a3cee_permanent_id, attachment_id
        FROM rel_ga_f5a3cee_permanent_2_attachment
        WHERE f5a3cee_permanent_id IN %s
        ORDER BY f5a3cee_permanent_id, attachment_id
        """,
        (tuple(line_ids),),
    )
    result = {}
    for line_id, attachment_id in cr.fetchall():
        result.setdefault(line_id, []).append(attachment_id)
    return result


def _content_key(attachment):
    """Return what makes two attachments the same document.

    :param attachment: ``ir.attachment`` record
    :return: the checksum, else the URL, else the attachment itself
    :rtype: tuple
    """
    if attachment.checksum:
        return ("checksum", attachment.checksum)
    if attachment.url:
        return ("url", attachment.url)
    return ("id", attachment.id)


def _group_files(group, links, keys):
    """Collect the documents of the lines of one repository.

    :param list group: line dicts of the repository, oldest period first
    :param dict links: attachment ids per line id
    :param dict keys: content key per attachment id
    :return: usage of every document, by content key
    :rtype: dict
    """
    files = {}
    for line in group:
        for attachment_id in links.get(line["id"], []):
            usage = files.setdefault(
                keys[attachment_id],
                {
                    "attachment_id": attachment_id,
                    "date_start": line["date_start"],
                    "last_end": line["date_end"],
                    "verified": False,
                },
            )
            if line["date_end"] and (
                not usage["last_end"] or line["date_end"] > usage["last_end"]
            ):
                usage["last_end"] = line["date_end"]
            if line["state"] == "done" and line["complete_ok"]:
                usage["verified"] = True
    return files


def _get_reference_date(group, links):
    """Return the end of the latest done worksheet that has attachments.

    :param list group: line dicts of one repository
    :param dict links: attachment ids per line id
    :return: the date, or ``None`` without such a worksheet
    :rtype: date
    """
    dates = [
        line["date_end"]
        for line in group
        if line["state"] == "done" and line["date_end"] and links.get(line["id"])
    ]
    return max(dates) if dates else None


def _find_item(repository, content_key):
    """Find a file of the repository holding a document.

    :param repository: ``client_permanent_file`` record
    :param tuple content_key: result of ``_content_key``
    :return: the first matching file, may be empty
    :rtype: recordset
    """
    kind, value = content_key
    items = repository.sudo().item_ids
    if kind == "checksum":
        found = items.filtered(lambda item: item.checksum == value)
    elif kind == "url":
        found = items.filtered(lambda item: item.attachment_id.url == value)
    else:
        found = items.browse()
    return found[:1]


def _create_item(env, repository, usage, reference):
    """Create the file of one document with a copy of its attachment.

    :param env: the migration environment
    :param repository: ``client_permanent_file`` record
    :param dict usage: usage of the document, see ``_group_files``
    :param reference: end of the latest done worksheet with attachments
    :return: the new file
    :rtype: recordset
    """
    original = env["ir.attachment"].browse(usage["attachment_id"])
    attachment = _copy_attachment(env, original)
    vals = {
        "file_id": repository.id,
        "attachment_id": attachment.id,
        "name": original.name,
        "date_start": usage["date_start"],
    }
    if reference and usage["last_end"] and usage["last_end"] < reference:
        vals["date_end"] = usage["last_end"]
    item = env["client_permanent_file.item"].create(vals)
    if usage["verified"]:
        # Verified only once the attachment is linked, which locks it.
        item._system_write({"state": "verified"})
    return item


def _copy_attachment(env, original):
    """Copy an attachment, not linked to any record yet.

    The copy must hold the same content.  When the stored file cannot be
    read, the copy points to the same stored file as the original.

    :param env: the migration environment
    :param original: ``ir.attachment`` record
    :return: the copy
    :rtype: recordset
    """
    attachment = original.with_context(image_no_postprocess=True).copy(
        {"res_model": False, "res_id": False, "res_field": False}
    )
    attachment.flush()
    if original.checksum and attachment.checksum != original.checksum:
        _logger.warning(
            "Content of attachment %s could not be copied, reference kept.",
            original.id,
        )
        openupgrade.logged_query(
            env.cr,
            """
            UPDATE ir_attachment AS c
            SET store_fname = o.store_fname, db_datas = o.db_datas,
                checksum = o.checksum, file_size = o.file_size,
                mimetype = o.mimetype
            FROM ir_attachment AS o
            WHERE c.id = %s AND o.id = %s
            """,
            (attachment.id, original.id),
        )
        attachment.invalidate_cache()
    return attachment


def _recompute_completion(env, line_ids):
    """Compute the completion of the lines that follow the repository.

    :param env: the migration environment
    :param list line_ids: ids of lines without snapshot
    """
    if not line_ids:
        return
    Line = env["general_audit_ws_f5a3cee.permanent"]
    env.add_to_compute(Line._fields["complete_ok"], Line.browse(line_ids))

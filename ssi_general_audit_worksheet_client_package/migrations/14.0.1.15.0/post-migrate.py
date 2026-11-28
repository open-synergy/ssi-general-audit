# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

import logging

from openupgradelib import openupgrade

from odoo.addons.ssi_general_audit_worksheet_client_package.models.client_permanent_file_item import (  # noqa: E501
    SYSTEM_CONTEXT_KEY,
    SYSTEM_TOKEN,
)
from odoo.addons.ssi_general_audit_worksheet_client_package.models.ga_f5a3cee.general_audit_ws_f5a3cee_file_owner_mixin import (  # noqa: E501
    get_verification_date,
)

_logger = logging.getLogger(__name__)

# Field of the file, table of the lines, attachment relation and its column.
_SOURCES = (
    (
        "primary_id",
        "general_audit_ws_f5a3cee_primary",
        "rel_ga_f5a3cee_primary_2_attachment",
        "f5a3cee_primary_id",
    ),
    (
        "current_id",
        "general_audit_ws_f5a3cee_current",
        "rel_ga_f5a3cee_current_2_attachment",
        "f5a3cee_current_id",
    ),
    (
        "detail_line_id",
        "general_audit_ws_f5a3cee_detail_line",
        "rel_ga_f5a3cee_detail_line_2_attachment",
        "f5a3cee_detail_line_id",
    ),
)
_BATCH_SIZE = 1000
# Worksheet states whose lines keep their date.
_CONFIRMED_STATES = ("confirm", "done")


@openupgrade.migrate()
def migrate(env, version):
    """Create the line files and fill the dates that are still empty.

    Applies to the Primary, Current File and data lines.  A file of a
    completed line is verified, without verifier; the others are drafts.  The
    completion of every line is therefore unchanged, and lines without
    attachment are not touched.  The old links are kept.  Links that already
    have a file are skipped, so running the script again changes nothing.

    Dates that are filled are never changed.  On worksheets that are not
    confirmed, an empty date is filled when the line has a verified file with
    a verification date; Permanent File lines with a verified file are marked
    so that their date follows the repository from now on.

    It runs after the scripts of the earlier versions, so the lines they
    moved or created are included.

    :param env: the migration environment
    :param str version: version being migrated to (unused)
    """
    # Every link is read before the first file is created, which recomputes
    # the stored completion of the lines.
    vals_list = []
    for source in _SOURCES:
        vals_list += _read_file_values(env.cr, *source)
    File = env["general_audit_ws_f5a3cee.line_file"].with_context(
        **{SYSTEM_CONTEXT_KEY: SYSTEM_TOKEN}
    )
    for start in range(0, len(vals_list), _BATCH_SIZE):
        File.create(vals_list[start : start + _BATCH_SIZE])
    env["base"].flush()
    _logger.info(
        "Data Collection lines: %s files created, %s of them verified.",
        len(vals_list),
        len([vals for vals in vals_list if vals["state"] == "verified"]),
    )
    _fill_line_dates(env)
    _fill_permanent_dates(env)
    env["base"].flush()


def _fill_line_dates(env):
    """Fill the empty date of Primary, Current File and data lines.

    :param env: the migration environment
    """
    files = env["general_audit_ws_f5a3cee.line_file"].search(
        [("state", "=", "verified"), ("verified_date", "!=", False)]
    )
    count = 0
    for field_name, *_source in _SOURCES:
        lines = files.mapped(field_name).filtered(
            lambda line: not line.date
            and line.worksheet_id.state not in _CONFIRMED_STATES
        )
        lines._refresh_date_from_files()
        count += len(lines)
    _logger.info("Data Collection lines: %s empty dates filled.", count)


def _fill_permanent_dates(env):
    """Mark the dated Permanent File lines and fill their empty date.

    :param env: the migration environment
    """
    Line = env["general_audit_ws_f5a3cee.permanent"]
    lines = Line.search(
        [("permanent_file_id", "!=", False), ("snapshot_taken", "=", False)]
    )
    marked = filled = 0
    for line in lines:
        if line.worksheet_id.state in _CONFIRMED_STATES:
            continue
        verified = line._get_applicable_items().filtered(
            lambda item: item.state == "verified"
        )
        if not verified:
            continue
        vals = {"date_follows_files": True}
        dated = verified.filtered("verified_date")
        if dated and not line.date:
            vals["date"] = get_verification_date(dated)
            filled += 1
        line._system_write(vals)
        marked += 1
    _logger.info(
        "Permanent File lines: %s follow their files, %s empty dates filled.",
        marked,
        filled,
    )


def _read_file_values(cr, line_field, table, relation, column):
    """Return the values of the files still missing for one kind of line.

    :param cr: the database cursor
    :param str line_field: field of the file that points to the line
    :param str table: table of the lines
    :param str relation: relation table of the line attachments
    :param str column: column of the line in the relation table
    :return: one dict of file values per attachment link without a file
    :rtype: list
    """
    # The names come from the constant above, never from data.
    query = """
        SELECT l.id, r.attachment_id, l.complete_ok
        FROM {relation} AS r
        JOIN {table} AS l ON l.id = r.{column}
        WHERE NOT EXISTS (
            SELECT 1 FROM general_audit_ws_f5a3cee_line_file AS f
            WHERE f.{line_field} = l.id
            AND f.attachment_id = r.attachment_id
        )
        ORDER BY l.id, r.attachment_id
    """.format(
        relation=relation, table=table, column=column, line_field=line_field
    )
    openupgrade.logged_query(cr, query)
    return [
        {
            line_field: line_id,
            "attachment_id": attachment_id,
            "state": "verified" if complete_ok else "draft",
        }
        for line_id, attachment_id, complete_ok in cr.fetchall()
    ]

# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

import logging

from openupgradelib import openupgrade

from odoo.addons.ssi_general_audit_worksheet_client_package.models.client_permanent_file_item import (  # noqa: E501
    SYSTEM_CONTEXT_KEY,
    SYSTEM_TOKEN,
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


@openupgrade.migrate()
def migrate(env, version):
    """Create one file per attachment link of the Data Collection lines.

    Applies to the Primary, Current File and data lines.  A file of a
    completed line is verified, without verifier; the others are drafts.  The
    completion of every line is therefore unchanged, and lines without
    attachment are not touched.  The old links are kept.  Links that already
    have a file are skipped, so running the script again changes nothing.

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

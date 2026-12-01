# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

import logging

from openupgradelib import openupgrade

_logger = logging.getLogger(__name__)


@openupgrade.migrate()
def migrate(env, version):
    """Empty the Permanent File list of lines without a master item.

    A Permanent File line now requires a master item.  A line without one
    that has a date, attachments or is completed is moved to Current File
    with its attachment links; the other lines without one are removed.
    Running the script again changes nothing.

    On a database that does not have the Permanent File table yet there is
    nothing to move: the migration of version 14.0.1.9.0, which runs after
    this script, only puts lines with a master item in that table.

    :param env: the migration environment
    :param str version: version being migrated to (unused)
    """
    cr = env.cr
    if not openupgrade.table_exists(cr, "general_audit_ws_f5a3cee_permanent"):
        _logger.info("No Permanent File table, no line without master item.")
        return
    filled_ids = _get_filled_line_ids(cr)
    if filled_ids:
        _advance_current_sequence(cr)
    for line_id in filled_ids:
        _move_to_current(cr, line_id)
    openupgrade.logged_query(
        cr,
        """
        DELETE FROM general_audit_ws_f5a3cee_permanent
        WHERE data_collection_id IS NULL
        """,
    )
    _logger.info(
        "Permanent File lines without master item: %s moved to Current File, "
        "%s empty ones removed.",
        len(filled_ids),
        cr.rowcount - len(filled_ids),
    )


def _get_filled_line_ids(cr):
    """Return the lines without master item that hold work of the user.

    :param cr: the database cursor
    :return: ids of the lines with a date, attachments or completion
    :rtype: list
    """
    openupgrade.logged_query(
        cr,
        """
        SELECT p.id
        FROM general_audit_ws_f5a3cee_permanent AS p
        WHERE p.data_collection_id IS NULL
        AND (
            p.date IS NOT NULL
            OR p.complete_ok IS TRUE
            OR EXISTS (
                SELECT 1 FROM rel_ga_f5a3cee_permanent_2_attachment AS r
                WHERE r.f5a3cee_permanent_id = p.id
            )
        )
        ORDER BY p.id
        """,
    )
    return [row[0] for row in cr.fetchall()]


def _advance_current_sequence(cr):
    """Make sure new Current File ids do not collide with existing ones.

    :param cr: the database cursor
    """
    openupgrade.logged_query(
        cr,
        """
        SELECT setval(
            pg_get_serial_sequence('general_audit_ws_f5a3cee_current', 'id'),
            GREATEST(
                (SELECT MAX(id) FROM general_audit_ws_f5a3cee_current),
                nextval(
                    pg_get_serial_sequence(
                        'general_audit_ws_f5a3cee_current', 'id'
                    )
                )
            )
        )
        """,
    )


def _move_to_current(cr, line_id):
    """Copy one line and its attachment links to Current File.

    The line gets a new id.  As the upload wizard does, attachments that do
    not belong to a record yet are linked to the worksheet.  The original
    line is removed afterwards by the caller.

    :param cr: the database cursor
    :param int line_id: id of the Permanent File line
    """
    openupgrade.logged_query(
        cr,
        """
        INSERT INTO general_audit_ws_f5a3cee_current (
            worksheet_id, category_id, description, date, complete_ok,
            create_uid, create_date, write_uid, write_date
        )
        SELECT
            worksheet_id, category_id, description, date, complete_ok,
            create_uid, create_date, write_uid, write_date
        FROM general_audit_ws_f5a3cee_permanent
        WHERE id = %s
        RETURNING id
        """,
        (line_id,),
    )
    current_id = cr.fetchone()[0]
    openupgrade.logged_query(
        cr,
        """
        INSERT INTO rel_ga_f5a3cee_current_2_attachment
            (f5a3cee_current_id, attachment_id)
        SELECT %s, attachment_id
        FROM rel_ga_f5a3cee_permanent_2_attachment
        WHERE f5a3cee_permanent_id = %s
        """,
        (current_id, line_id),
    )
    openupgrade.logged_query(
        cr,
        """
        UPDATE ir_attachment AS a
        SET res_model = 'general_audit_ws_f5a3cee', res_id = p.worksheet_id
        FROM rel_ga_f5a3cee_permanent_2_attachment AS r
        JOIN general_audit_ws_f5a3cee_permanent AS p
            ON p.id = r.f5a3cee_permanent_id
        WHERE a.id = r.attachment_id
        AND p.id = %s
        AND COALESCE(a.res_id, 0) = 0
        """,
        (line_id,),
    )

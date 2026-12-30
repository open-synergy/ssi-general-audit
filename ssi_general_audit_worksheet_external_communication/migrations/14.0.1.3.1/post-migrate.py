# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
#
# Migration: 14.0.1.3.0 -> 14.0.1.3.1
#
# Changes: the two "Type of Communication" options of the TCWG checklist item
#          were spelled "TCGW". Odoo keeps existing translations on update, so
#          the stored ones are corrected here.

from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    """Correct the "TCGW" spelling in stored selection translations.

    Only the misspelled word is replaced, so wording adjusted by users
    is preserved.

    :param env: the migration environment
    :param version: the installed version of the module (unused)
    :return: nothing; updates ``ir_translation`` rows
    """
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE ir_translation AS t
        SET src = replace(t.src, 'TCGW', 'TCWG'),
            value = replace(t.value, 'TCGW', 'TCWG')
        FROM ir_model_data AS d
        WHERE d.module = %s
            AND d.model = 'ir.model.fields.selection'
            AND d.name IN %s
            AND t.name = 'ir.model.fields.selection,name'
            AND t.res_id = d.res_id
            AND (t.src LIKE %s OR t.value LIKE %s)
        """,
        (
            "ssi_general_audit_worksheet_external_communication",
            (
                "selection__general_audit_ws_c94e287_item__communication_type"
                "__audit_info",
                "selection__general_audit_ws_c94e287_item__communication_type"
                "__expected_info",
            ),
            "%TCGW%",
            "%TCGW%",
        ),
    )

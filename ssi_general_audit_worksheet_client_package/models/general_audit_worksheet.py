# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo import fields, models


class GeneralAuditWorksheet(models.Model):
    # Extension of the base worksheet: the inverse of the Data Collection
    # worksheet link, so the team allowed on a Permanent File repository
    # follows the responsible user and reviewer of that worksheet, and the
    # repository of its lines follows the General Audit.

    _name = "general_audit_worksheet"
    _inherit = [
        "general_audit_worksheet",
    ]

    permanent_file_ws_ids = fields.One2many(
        string="Data Collection Worksheets",
        comodel_name="general_audit_ws_f5a3cee",
        inverse_name="worksheet_id",
        help=(
            "Data Collection (f5a3cee) worksheets built on this worksheet. "
            "Used to keep the users allowed on the Permanent File repository "
            "up to date."
        ),
    )

    def write(self, vals):
        """Relink the Permanent File lines when the General Audit changes.

        :param dict vals: values to write
        :return: result of the parent ``write``
        :rtype: bool
        """
        result = super().write(vals)
        if "general_audit_id" in vals:
            self.sudo().mapped(
                "permanent_file_ws_ids.permanent_ids"
            )._sync_permanent_file()
        return result

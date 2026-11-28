# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo import models


class GeneralAudit(models.Model):
    # Extension of the General Audit: the Permanent File lines of its Data
    # Collection worksheet follow the client and the company of the audit.

    _name = "general_audit"
    _inherit = [
        "general_audit",
    ]

    def write(self, vals):
        """Relink the Permanent File lines when the client changes.

        Lines whose files are archived keep their repository.

        :param dict vals: values to write
        :return: result of the parent ``write``
        :rtype: bool
        """
        result = super().write(vals)
        if "partner_id" in vals or "company_id" in vals:
            lines = (
                self.env["general_audit_ws_f5a3cee.permanent"]
                .sudo()
                .search([("worksheet_id.general_audit_id", "in", self.ids)])
            )
            lines._sync_permanent_file()
        return result

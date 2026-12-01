# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo import fields, models


class ResPartner(models.Model):
    # Extension of the partner: the inverse of the audit client, so the team
    # allowed on a Permanent File repository follows the audits of the client.

    _name = "res.partner"
    _inherit = [
        "res.partner",
    ]

    permanent_file_audit_ids = fields.One2many(
        string="Permanent File Audits",
        comodel_name="general_audit",
        inverse_name="partner_id",
        help=(
            "General Audit engagements of this client. Used to keep the "
            "users allowed on the Permanent File repository up to date."
        ),
    )

# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo import _, api, fields, models


class SetClientAccountValidTo(models.TransientModel):
    """Set the Valid To date of several client accounts at once.

    Opened from the Action menu of the client account list. The accounts
    are written as the current user, so only a user who may change client
    accounts can close them.
    """

    _name = "set_client_account_valid_to"
    _description = "Set Client Account Valid To"

    @api.model
    def _default_account_ids(self):
        """Take the selected client accounts from the list view.

        :return: command list linking the selected accounts, or ``False``
            when the wizard is not opened from the client account list
        """
        if self.env.context.get("active_model") != "client_account":
            return False
        return [(6, 0, self.env.context.get("active_ids", []))]

    @api.model
    def _default_date_end(self):
        """Propose the last day of the audit before the latest one.

        Only when the selected accounts belong to one client that has at
        least two audit mappings.

        :return: the end date of the second latest mapping period, or
            ``False`` when it cannot be told
        """
        if self.env.context.get("active_model") != "client_account":
            return False
        accounts = self.env["client_account"].browse(
            self.env.context.get("active_ids", [])
        )
        partners = accounts.mapped("partner_id")
        if len(partners) != 1:
            return False
        mappings = self.env["client_account_mapping"].search(
            [("partner_id", "=", partners.id), ("state", "!=", "cancel")],
            order="date_start desc",
            limit=2,
        )
        if len(mappings) < 2:
            return False
        return mappings[1].date_end

    account_ids = fields.Many2many(
        string="Accounts",
        comodel_name="client_account",
        relation="rel_set_client_account_valid_to_account",
        column1="wizard_id",
        column2="account_id",
        default=lambda self: self._default_account_ids(),
        required=True,
        help="Client accounts that stop being valid on the date below.",
    )
    date_end = fields.Date(
        string="Valid To",
        required=True,
        default=lambda self: self._default_date_end(),
        help="Last day the accounts are valid, this day included. It cannot "
        "be before the Valid From of an account.",
    )

    def action_set(self):
        """Write Valid To on the selected accounts.

        :raises ValidationError: when the date is before the Valid From
            of one of the accounts
        :return: an ``ir.actions.client`` displaying the result and
            closing the wizard
        """
        self.ensure_one()
        self.account_ids.write({"date_end": self.date_end})
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "type": "success",
                "title": _("Set Valid To"),
                "message": _("%(count)s accounts are valid until %(date)s.")
                % {"count": len(self.account_ids), "date": self.date_end},
                "sticky": False,
                "next": {"type": "ir.actions.act_window_close"},
            },
        }

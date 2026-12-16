# Copyright 2026 PT. Open Source Integra Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo_yaml_test import YamlTransactionCase

from odoo.exceptions import UserError
from odoo.tests import tagged


@tagged("post_install", "-at_install")
class TestSetClientAccountValidTo(YamlTransactionCase):
    """Tests for the Set Valid To wizard of the client account list.

    Pure Python -- trigger P1 (L-01: the returned action of ``action_set``
    cannot be asserted from a scenario) and P10 (L-09..L-11: the wizard
    reads its accounts from the context of the list view).
    """

    def setUp(self):
        """Create a client with two accounts.

        :return: None
        """
        super().setUp()
        self.partner = self.env["res.partner"].create(
            {"name": "Test Client - Set Valid To", "is_company": True}
        )
        Account = self.env["client_account"]
        self.first = Account.create(
            {"code": "SV-1", "name": "First", "partner_id": self.partner.id}
        )
        self.second = Account.create(
            {
                "code": "SV-2",
                "name": "Second",
                "partner_id": self.partner.id,
                "date_start": "2026-01-01",
            }
        )

    def _create_wizard(self, accounts, date_end):
        """Open the wizard on a selection of accounts.

        :param accounts: ``client_account`` records selected in the list
        :param date_end: Valid To typed in the dialog
        :return: the ``set_client_account_valid_to`` record
        """
        wizard = self.env["set_client_account_valid_to"].with_context(
            active_model="client_account", active_ids=accounts.ids
        )
        return wizard.create({"date_end": date_end})

    def test_set_valid_to_on_selected_accounts(self):
        """The date is written on every selected account and the dialog closes.

        Pure Python -- trigger P1 (L-01: returned action).
        """
        accounts = self.first | self.second
        wizard = self._create_wizard(accounts, "2026-12-31")
        self.assertEqual(wizard.account_ids, accounts)
        result = wizard.action_set()
        self.assertEqual(accounts.mapped("date_end"), [wizard.date_end] * 2)
        self.assertEqual(
            result["params"]["next"], {"type": "ir.actions.act_window_close"}
        )

    def test_date_before_valid_from_is_rejected(self):
        """A Valid To before the Valid From of an account is refused.

        Pure Python -- trigger P10 (L-09..L-11: context-driven fixture).
        """
        wizard = self._create_wizard(self.second, "2025-12-31")
        with self.assertRaises(UserError):
            wizard.action_set()

    def test_no_default_date_without_two_mappings(self):
        """No date is proposed for a client without earlier audits.

        Pure Python -- trigger P10 (L-09..L-11: context-driven default).
        """
        wizard = self.env["set_client_account_valid_to"].with_context(
            active_model="client_account", active_ids=self.first.ids
        )
        self.assertFalse(wizard.default_get(["date_end"]).get("date_end"))

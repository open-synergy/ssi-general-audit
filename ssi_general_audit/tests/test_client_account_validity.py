# Copyright 2026 PT. Open Source Integra Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

import base64

from odoo_yaml_test import YamlTransactionCase

from odoo.tests import tagged


@tagged("post_install", "-at_install")
class TestClientAccountValidity(YamlTransactionCase):
    """Tests for the validity period of client accounts.

    Covers open-synergy/ssi-general-audit#865: Load Client Accounts maps
    the accounts valid in the audit period, and the import wizard warns
    about accounts outside that period.
    """

    def _create_mapping(self, label):
        """Build a draft ``client_account_mapping`` for a fresh client.

        Pure Python -- trigger P10 (L-09..L-11: the fixture needs a
        ``general_audit`` opened through several dependent master data
        records, which is impractical to build in one ``EVAL:``
        expression).

        :param label: short unique label used to name every fixture
            record created, so parallel test methods do not collide
        :return: tuple ``(mapping, partner)`` -- the draft
            ``client_account_mapping`` and its client ``res.partner``
        """
        self.env["ir.config_parameter"].sudo().set_param(
            "ssi_general_audit.max_number_of_cpa_license", "100"
        )
        partner = self.env["res.partner"].create(
            {"name": "Test Client - %s" % label, "is_company": True}
        )
        accountant = self.env["res.partner"].create(
            {"name": "Test Accountant - %s" % label}
        )
        cpa_category = self.env.ref(
            "ssi_partner_identification_cpa_license"
            ".partner_identification_accountant_cpa_license"
        )
        self.env["res.partner.id_number"].create(
            {
                "partner_id": accountant.id,
                "category_id": cpa_category.id,
                "name": "CPA-%s" % label.upper().replace(" ", ""),
            }
        )
        account_type_set = self.env["client_account_type_set"].create(
            {"name": "Type Set - %s" % label, "code": "/"}
        )
        standard = self.env["accountant.financial_accounting_standard"].create(
            {"name": "Standard - %s" % label, "code": "/"}
        )
        audit = self.env["general_audit"].create(
            {
                "title": "Audit - %s" % label,
                "partner_id": partner.id,
                "accountant_id": accountant.id,
                "account_type_set_id": account_type_set.id,
                "financial_accounting_standard_id": standard.id,
                "date_start": "2026-01-01",
                "date_end": "2026-12-31",
                "need_interim": False,
                "need_previous": False,
                "num_of_consecutive_audit_firm": 1,
                "num_of_consecutive_audit_accountant": 1,
            }
        )
        audit.action_open()
        mapping = self.env["client_account_mapping"].create(
            {"general_audit_id": audit.id}
        )
        return mapping, partner

    def test_client_account_validity(self):
        """Run the load-client-accounts and validity constraint scenario."""
        self.run_yaml_scenario("test_data_client_account_validity.yaml")

    def test_import_out_of_period_account_is_warned(self):
        """An expired account is mapped, left unchanged and reported.

        Pure Python -- trigger P1 (L-01: the returned notification of
        ``button_import`` cannot be asserted from a scenario).
        """
        mapping, partner = self._create_mapping("Import Expired")
        account = self.env["client_account"].create(
            {
                "code": "OLD-EXP",
                "name": "Expired",
                "partner_id": partner.id,
                "date_end": "2025-12-31",
            }
        )
        wizard = self.env["import_client_account"].create(
            {
                "mapping_id": mapping.id,
                "has_header": False,
                "data": base64.b64encode(b"OLD-EXP,Expired,,\nNEW-1,New,,\n"),
            }
        )
        result = wizard.button_import()
        self.assertIn(
            "Not valid in the audit period: OLD-EXP", result["params"]["message"]
        )
        self.assertNotIn("NEW-1", result["params"]["message"])
        self.assertEqual(result["params"]["type"], "warning")
        self.assertEqual(str(account.date_end), "2025-12-31")
        self.assertIn(account, mapping.detail_ids.mapped("account_id"))

    def test_load_account_ok_from_second_mapping(self):
        """Loading is offered from the second audit period, never on the first.

        Pure Python -- trigger P10 (L-09..L-11: same fixture as above).
        """
        first, partner = self._create_mapping("Load Button")
        self.assertFalse(first.load_account_ok)
        account = self.env["client_account"].create(
            {"code": "A-1", "name": "Account", "partner_id": partner.id}
        )
        self.env["client_account_mapping.detail"].create(
            {"mapping_id": first.id, "account_id": account.id}
        )
        previous = first.general_audit_id
        audit = self.env["general_audit"].create(
            {
                "title": "Audit - Next Period",
                "partner_id": partner.id,
                "accountant_id": previous.accountant_id.id,
                "account_type_set_id": previous.account_type_set_id.id,
                "financial_accounting_standard_id": (
                    previous.financial_accounting_standard_id.id
                ),
                "date_start": "2027-01-01",
                "date_end": "2027-12-31",
                "need_interim": False,
                "need_previous": False,
                "num_of_consecutive_audit_firm": 2,
                "num_of_consecutive_audit_accountant": 2,
            }
        )
        audit.action_open()
        second = self.env["client_account_mapping"].create(
            {"general_audit_id": audit.id}
        )
        self.assertTrue(second.load_account_ok)
        first.invalidate_cache()
        self.assertFalse(first.load_account_ok)

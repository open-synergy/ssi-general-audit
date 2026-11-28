# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo_yaml_test import YamlTransactionCase

from odoo.tests import tagged


@tagged("post_install", "-at_install")
class TestPermanentFile(YamlTransactionCase):
    """Tests of the Permanent File repository and its actions."""

    def test_permanent_file(self):
        """Run the repository and action scenarios."""
        self.run_yaml_scenario("test_data_permanent_file.yaml")

    def test_get_or_create_returns_same_repository(self):
        """Return the existing repository on the second call.

        Python-only test, trigger P1 (limitation L-01): the ``call`` action
        discards the record returned by the method.
        """
        partner = self.env["res.partner"].create({"name": "PF Get Or Create"})
        master = self.env["general_audit_data_collection"].create(
            {
                "name": "PF get or create item",
                "code": "/",
                "type": "permanent_file",
                "category_id": self.env.ref(
                    "ssi_general_audit_worksheet_client_package"
                    ".general_audit_data_collection_category_1_ffbc1f1d"
                ).id,
            }
        )
        repository = self.env["client_permanent_file"]
        first = repository._get_or_create(partner, master)
        second = repository._get_or_create(partner, master)
        self.assertEqual(first, second)
        self.assertEqual(first.company_id, self.env.company)

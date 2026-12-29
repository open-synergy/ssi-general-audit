# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo_yaml_test import YamlTransactionCase

from odoo.tests import tagged


@tagged("post_install", "-at_install")
class TestGeneralAuditWSc0d0898(YamlTransactionCase):
    """Scenario tests for the Going Concern Analysis worksheet."""

    def test_general_audit_ws_c0d0898(self):
        """Run the Going Concern Analysis worksheet scenarios."""
        self.run_yaml_scenario("test_data_general_audit_ws_c0d0898.yaml")

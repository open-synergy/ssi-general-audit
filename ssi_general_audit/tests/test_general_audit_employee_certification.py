# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo_yaml_test import YamlTransactionCase

from odoo.tests import tagged


@tagged("post_install", "-at_install")
class TestGeneralAuditEmployeeCertification(YamlTransactionCase):
    """Scenario tests for the audit certifications of an employee."""

    def test_general_audit_employee_certification(self):
        """Run the attachment access and validation scenarios.

        :return: ``None``
        """
        self.run_yaml_scenario("test_data_general_audit_employee_certification.yaml")

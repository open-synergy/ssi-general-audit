# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo_yaml_test import YamlTransactionCase

from odoo.tests import tagged


@tagged("post_install", "-at_install")
class TestPermanentFileAccess(YamlTransactionCase):
    """Tests of the access rights on the Permanent File repository."""

    def test_permanent_file_access(self):
        """Run the team access and verifier role scenarios."""
        self.run_yaml_scenario("test_data_permanent_file_access.yaml")

    def test_permanent_file_archive_access(self):
        """Run the read only access to archived documents scenarios."""
        self.run_yaml_scenario("test_data_permanent_file_archive_access.yaml")

# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo_yaml_test import YamlTransactionCase

from odoo.tests import tagged


@tagged("post_install", "-at_install")
class TestPermanentFileLock(YamlTransactionCase):
    """Tests of the locks on Permanent File documents and attachments."""

    def test_permanent_file_lock(self):
        """Run the locked field and locked attachment scenarios."""
        self.run_yaml_scenario("test_data_permanent_file_lock.yaml")

    def test_permanent_file_snapshot_lock(self):
        """Run the locked archive and archived attachment scenarios."""
        self.run_yaml_scenario("test_data_permanent_file_snapshot_lock.yaml")

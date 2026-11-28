# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo_yaml_test import YamlTransactionCase

from odoo.tests import tagged


@tagged("post_install", "-at_install")
class TestLineFile(YamlTransactionCase):
    """Tests of the files of Primary, Current File and data lines."""

    def test_line_file(self):
        """Run the file verification scenarios of the worksheet lines."""
        self.run_yaml_scenario("test_data_line_file.yaml")

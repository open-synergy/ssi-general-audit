# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

import base64

# HttpSavepointCase -- NOT HttpCase. 14.0's plain HttpCase has no cls.env
# in setUpClass, and the Pre-Condition fixture below needs it there.
from odoo.tests import HttpSavepointCase, tagged

from .ui_fixture import create_populate_worksheet

PREFIX = "ssi_general_audit_worksheet_client_package_permanent_file_item_"


@tagged("post_install", "-at_install")
class TestUiClientPermanentFileItem(HttpSavepointCase):
    """Tour tests for the ``client_permanent_file_item`` instructions."""

    @classmethod
    def setUpClass(cls):
        """Create a worksheet with one document per work instruction.

        The documents are uploaded by the superuser, so that the admin of
        the tours may verify them.  The documents to retire and replace are
        verified, the others stay drafts.
        """
        super().setUpClass()
        cls.worksheet = create_populate_worksheet(cls.env, "TOUR-PF-DOCUMENT")
        cls.worksheet.action_populate_details()
        line = cls.worksheet.permanent_ids.filtered(
            lambda record: record.description == "Tour permanent item"
        )
        for name in ("VERIFY", "RETIRE", "REPLACE", "VOID"):
            attachment = cls.env["ir.attachment"].create(
                {
                    "name": "TOUR-DOC-%s" % name,
                    "datas": base64.b64encode(name.encode()),
                }
            )
            item = cls.env["client_permanent_file.item"].create(
                {
                    "file_id": line.permanent_file_id.id,
                    "attachment_id": attachment.id,
                    "date_start": "2026-01-01",
                }
            )
            if name in ("RETIRE", "REPLACE"):
                item.with_user(cls.env.ref("base.user_admin")).action_verify()

    def test_verify(self):
        """Run the Verify tour.

        IK: docs/client_permanent_file_item/01-verify.md

        The Download button is only asserted, never clicked.
        """
        self.start_tour("/web", PREFIX + "verify", login="admin")

    def test_retire(self):
        """Run the Retire tour, including Cancel Retirement.

        IK: docs/client_permanent_file_item/02-retire.md
        """
        self.start_tour("/web", PREFIX + "retire", login="admin")

    def test_replace(self):
        """Run the Replace tour up to the wizard.

        IK: docs/client_permanent_file_item/03-replace.md

        The tour closes the wizard: it cannot choose a file to upload.
        """
        self.start_tour("/web", PREFIX + "replace", login="admin")

    def test_void(self):
        """Run the Void tour.

        IK: docs/client_permanent_file_item/04-void.md
        """
        self.start_tour("/web", PREFIX + "void", login="admin")

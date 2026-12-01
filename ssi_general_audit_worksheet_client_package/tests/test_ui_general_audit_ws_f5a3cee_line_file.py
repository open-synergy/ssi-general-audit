# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

import base64

# HttpSavepointCase -- NOT HttpCase. 14.0's plain HttpCase has no cls.env
# in setUpClass, and the Pre-Condition fixture below needs it there.
from odoo.tests import HttpSavepointCase, tagged

from .ui_fixture import create_populate_worksheet

PREFIX = "ssi_general_audit_worksheet_client_package_line_file_"


@tagged("post_install", "-at_install")
class TestUiGeneralAuditWsF5a3ceeLineFile(HttpSavepointCase):
    """Tour tests for the line file work instructions."""

    @classmethod
    def setUpClass(cls):
        """Create a worksheet with one file per work instruction.

        The files are added by the superuser, so that the admin of the tours
        may verify them.  The file whose verification is cancelled is
        verified, the others stay drafts.
        """
        super().setUpClass()
        cls.worksheet = create_populate_worksheet(cls.env, "TOUR-LINE-FILE")
        cls.worksheet.action_populate_details()
        verify_line = cls.env["general_audit_ws_f5a3cee.primary"].create(
            {"worksheet_id": cls.worksheet.id, "description": "Tour verify line"}
        )
        cancel_line = cls.env["general_audit_ws_f5a3cee.current"].create(
            {"worksheet_id": cls.worksheet.id, "description": "Tour cancel line"}
        )
        data_line = cls.worksheet.detail_ids.line_ids.filtered(
            lambda line: line.name == "Tour account item"
        )
        cls._create_file("primary_id", verify_line, "TOUR-LF-VERIFY")
        cancel_file = cls._create_file("current_id", cancel_line, "TOUR-LF-CANCEL")
        cancel_file.with_user(cls.env.ref("base.user_admin")).action_verify()
        cls._create_file("detail_line_id", data_line, "TOUR-LF-DELETE")

    @classmethod
    def _create_file(cls, field_name, line, name):
        """Add a draft file to a line.

        :param str field_name: field of the file that points to the line
        :param line: Primary, Current File or data line
        :param str name: name of the attachment
        :return: the new file
        :rtype: recordset
        """
        attachment = cls.env["ir.attachment"].create(
            {"name": name, "datas": base64.b64encode(name.encode())}
        )
        return cls.env["general_audit_ws_f5a3cee.line_file"].create(
            {field_name: line.id, "attachment_id": attachment.id}
        )

    def test_verify(self):
        """Run the Verify tour on a Primary line.

        IK: docs/general_audit_ws_f5a3cee_line_file/01-verify.md

        The Download button is only asserted, never clicked.
        """
        self.start_tour("/web", PREFIX + "verify", login="admin")

    def test_cancel_verification(self):
        """Run the Cancel Verification tour on a Current File line.

        IK: docs/general_audit_ws_f5a3cee_line_file/02-cancel-verification.md
        """
        self.start_tour("/web", PREFIX + "cancel_verification", login="admin")

    def test_delete(self):
        """Run the Delete tour on a data line inside a Details line.

        IK: docs/general_audit_ws_f5a3cee_line_file/03-delete.md
        """
        self.start_tour("/web", PREFIX + "delete", login="admin")

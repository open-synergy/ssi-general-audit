# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

import base64

from odoo_yaml_test import YamlTransactionCase

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from ..models.client_permanent_file_item import MERGE_CONTEXT_KEY, SYSTEM_TOKEN
from .ui_fixture import create_open_general_audit, create_populate_worksheet

_MODULE = "ssi_general_audit_worksheet_client_package."
_BYPASS = {"bypass_policy_check": True}


@tagged("post_install", "-at_install")
class TestLineRules(YamlTransactionCase):
    """Access, state and file rules of the Data Collection worksheet.

    Python-only test, trigger P10 (limitation L-09): the users, their team
    membership and the encoded files are built in Python.
    """

    def setUp(self):
        """Create a populated worksheet and the users of its engagement."""
        super().setUp()
        user_group = _MODULE + "general_audit_ws_f5a3cee_user_group"
        groups = ["base.group_user", user_group]
        self.responsible = self._create_user("rules_responsible", groups)
        self.reviewer = self._create_user("rules_reviewer", groups)
        self.member = self._create_user("rules_member", groups)
        self.colleague = self._create_user("rules_colleague", groups)
        self.outsider = self._create_user("rules_outsider", groups)
        self.portal = self._create_user("rules_portal", ["base.group_portal"])
        self.worksheet = create_populate_worksheet(self.env, "F5A3CEE-RULES")
        self.worksheet.write({"user_id": self.responsible.id})
        audit = self.worksheet.general_audit_id
        audit.write(
            {
                "reviewer_id": self.reviewer.id,
                "team_allocation_user_ids": [
                    (4, self.member.id),
                    (4, self.colleague.id),
                ],
            }
        )
        self.worksheet.with_user(self.responsible).action_populate_details()
        self.primary = self.worksheet.primary_ids[0]
        self.permanent = self.worksheet.permanent_ids[0]

    def _create_user(self, login, groups):
        """Create a user with the given groups.

        :param str login: login and name of the user
        :param list groups: XML ids of the groups
        :return: the user
        :rtype: recordset
        """
        return (
            self.env["res.users"]
            .with_context(no_reset_password=True)
            .create(
                {
                    "name": login,
                    "login": login,
                    "groups_id": [(6, 0, [self.env.ref(xml).id for xml in groups])],
                }
            )
        )

    def _attachment(self, content, user=None, **values):
        """Create an attachment holding the given text.

        :param str content: name and content of the attachment
        :param user: creator, the superuser if empty
        :return: the attachment
        :rtype: recordset
        """
        model = self.env["ir.attachment"]
        if user:
            model = model.with_user(user)
        data = base64.b64encode(content.encode())
        return model.create(dict({"name": content, "datas": data}, **values))

    def _file(self, line, content, user):
        """Add a draft file to a line as a user.

        :return: the file
        :rtype: recordset
        """
        return (
            self.env["general_audit_ws_f5a3cee.line_file"]
            .with_user(user)
            .create(
                {
                    line._file_inverse_name: line.id,
                    "attachment_id": self._attachment(content, user).id,
                }
            )
        )

    def _document(self, content, **values):
        """Add a draft document to the repository of the Permanent File line.

        :return: the document
        :rtype: recordset
        """
        values.setdefault("date_start", "2026-01-01")
        return self.env["client_permanent_file.item"].create(
            dict(
                values,
                file_id=self.permanent.permanent_file_id.id,
                attachment_id=self._attachment(content).id,
            )
        )

    def _confirm(self):
        """Fill the conclusion and confirm the worksheet."""
        conclusion = self.env["general_audit_worksheet_conclusion"].search([], limit=1)
        self.worksheet.write({"conclusion_id": conclusion.id, "conclusion": "Done"})
        self.worksheet.with_context(**_BYPASS).action_confirm()

    def _empty_worksheet(self, number):
        """Create an open Data Collection without any line.

        :param str number: number of its General Audit
        :return: the ``general_audit_ws_f5a3cee`` record
        :rtype: recordset
        """
        admin = self.env.ref("base.user_admin")
        worksheet = (
            self.env["general_audit_ws_f5a3cee"]
            .with_user(admin)
            .create(
                {
                    "general_audit_id": create_open_general_audit(self.env, number).id,
                    "type_id": self.env.ref(_MODULE + "worksheet_type_f5a3cee").id,
                }
            )
        )
        worksheet.action_open()
        return worksheet.sudo()

    def test_responsible_changes_lines(self):
        """Let the responsible user add, change and delete lines.

        Python-only test, trigger P10 (limitation L-09): the fixture encodes
        files and builds the users of the engagement.
        """
        line = (
            self.env["general_audit_ws_f5a3cee.current"]
            .with_user(self.responsible)
            .create({"worksheet_id": self.worksheet.id, "description": "manual"})
        )
        line.write({"complete_ok": True})
        self.assertTrue(line.line_edit_ok)
        line.unlink()

    def test_team_only_reads_lines(self):
        """Refuse changes of lines by the team, but accept its files.

        Python-only test, trigger P10 (limitation L-09): the fixture encodes
        files and builds the users of the engagement.
        """
        line = self.primary.with_user(self.member)
        self.assertTrue(line.description)
        self.assertFalse(line.line_edit_ok)
        with self.assertRaises(AccessError):
            line.write({"description": "team"})
        with self.assertRaises(AccessError):
            line.unlink()
        document = self._file(self.primary, "team file", self.member)
        document.action_verify()
        self.assertEqual(document.state, "verified")

    def test_outsiders_are_refused(self):
        """Refuse users outside the engagement and portal users.

        Python-only test, trigger P10 (limitation L-09): the fixture encodes
        files and builds the users of the engagement.
        """
        with self.assertRaises(AccessError):
            self.primary.with_user(self.outsider).read(["description"])
        with self.assertRaises(AccessError):
            self.env["general_audit_ws_f5a3cee.primary"].with_user(
                self.portal
            ).search_count([])

    def test_lines_stay_on_their_worksheet(self):
        """Refuse to move a line and to change lines after confirmation.

        Python-only test, trigger P10 (limitation L-09): the fixture encodes
        files and builds the users of the engagement.
        """
        other = self._empty_worksheet("F5A3CEE-RULES-B")
        other.write({"user_id": self.responsible.id})
        line = self.primary.with_user(self.responsible)
        with self.assertRaises(UserError):
            line.write({"worksheet_id": other.id})
        self._confirm()
        with self.assertRaises(UserError):
            line.write({"description": "late"})

    def test_retire_never_extends(self):
        """Refuse a later end date and restore it when cancelled.

        Python-only test, trigger P10 (limitation L-09): the fixture encodes
        files and builds the users of the engagement.
        """
        document = self._document("retire", date_end="2026-12-31")
        document.action_verify()
        with self.assertRaises(UserError):
            document.action_retire("Later", "2030-01-01")
        document.action_retire("Earlier", "2026-06-30")
        document.action_unretire()
        self.assertEqual(str(document.date_end), "2026-12-31")

    def test_merged_duplicates_stay_retirable(self):
        """Retire a document that overlaps its copy after a client merge.

        Python-only test, trigger P10 (limitation L-09): the fixture encodes
        files and builds the users of the engagement.
        """
        first = self._document("twin")
        merge = {MERGE_CONTEXT_KEY: SYSTEM_TOKEN}
        self.env["client_permanent_file.item"].with_context(**merge).create(
            {
                "file_id": first.file_id.id,
                "attachment_id": self._attachment("twin").id,
                "date_start": "2026-01-01",
            }
        )
        first.action_verify()
        first.action_retire("Duplicate", "2026-06-30")
        self.assertEqual(str(first.date_end), "2026-06-30")

    def test_void_document_blocks_approval(self):
        """Refuse to approve an archive that holds a void document.

        Python-only test, trigger P10 (limitation L-09): the fixture encodes
        files and builds the users of the engagement.
        """
        document = self._document("approval")
        document.action_verify()
        self._confirm()
        document.action_void("Wrong")
        with self.assertRaises(UserError):
            self.worksheet.with_context(**_BYPASS).action_approve_approval()

    def test_cancel_keeps_verified_documents(self):
        """Archive only verified documents when cancelled unconfirmed.

        Python-only test, trigger P10 (limitation L-09): the fixture encodes
        files and builds the users of the engagement.
        """
        verified = self._document("kept")
        verified.action_verify()
        draft = self._document("left out")
        self.worksheet.with_context(**_BYPASS).action_cancel()
        self.assertTrue(self.permanent.snapshot_taken)
        self.assertIn(verified, self.permanent.snapshot_item_ids)
        self.assertNotIn(draft, self.permanent.snapshot_item_ids)
        self.assertFalse(self.permanent.complete_ok)

    def test_confirm_needs_a_line(self):
        """Refuse to confirm a worksheet without any line.

        Python-only test, trigger P10 (limitation L-09): the fixture encodes
        files and builds the users of the engagement.
        """
        worksheet = self._empty_worksheet("F5A3CEE-RULES-C")
        conclusion = self.env["general_audit_worksheet_conclusion"].search([], limit=1)
        worksheet.write({"conclusion_id": conclusion.id, "conclusion": "Done"})
        with self.assertRaisesRegex(UserError, "no lines"):
            worksheet.with_context(**_BYPASS).action_confirm()

    def test_draft_files_belong_to_uploader_and_verifiers(self):
        """Let only the uploader and verifiers change draft files.

        Python-only test, trigger P10 (limitation L-09): the fixture encodes
        files and builds the users of the engagement.
        """
        line_file = self._file(self.primary, "draft", self.member)
        document = self._document("draft document")
        for record in (line_file, document):
            for user in (self.colleague, self.responsible):
                with self.assertRaises(AccessError):
                    record.with_user(user).write({"name": "other"})
                with self.assertRaises(AccessError):
                    record.attachment_id.with_user(user).write({"name": "other"})
            record.with_user(self.reviewer).write({"name": "reviewed"})
        line_file.with_user(self.member).write({"name": "own"})

    def test_upload_again_after_a_refused_submit(self):
        """Accept files that Odoo linked to the upload window itself.

        Python-only test, trigger P10 (limitation L-09): the fixture encodes
        files and builds the users of the engagement.
        """
        wizard_model = "general_audit_ws_f5a3cee_attachment_upload"
        wizard = (
            self.env[wizard_model]
            .with_user(self.member)
            .with_context(active_model=self.primary._name, active_id=self.primary.id)
            .create({})
        )
        attachment = (
            self.env["ir.attachment"]
            .with_user(self.member)
            .create(
                {
                    "name": "second try",
                    "datas": base64.b64encode(b"second try"),
                    "res_model": wizard_model,
                    "res_id": wizard.id,
                }
            )
        )
        wizard.attachment_ids = attachment
        wizard.action_submit()
        self.assertIn(attachment, self.primary.sudo().file_ids.attachment_id)
        self.assertEqual(attachment.sudo().res_model, self.worksheet._name)
        self.assertEqual(attachment.sudo().res_id, self.worksheet.id)

    def test_attachment_of_another_record_is_refused(self):
        """Refuse an attachment that already belongs to another record.

        Python-only test, trigger P10 (limitation L-09): the fixture encodes
        files and builds the users of the engagement.
        """
        partner = self.worksheet.general_audit_id.partner_id
        foreign = self._attachment(
            "foreign", res_model=partner._name, res_id=partner.id
        )
        with self.assertRaises(UserError):
            self.env["general_audit_ws_f5a3cee.line_file"].with_user(
                self.responsible
            ).create({"primary_id": self.primary.id, "attachment_id": foreign.id})

    def test_same_content_once_per_line(self):
        """Refuse the same content twice on one line.

        Python-only test, trigger P10 (limitation L-09): the fixture encodes
        files and builds the users of the engagement.
        """
        self._file(self.primary, "same", self.member)
        with self.assertRaises(ValidationError):
            self._file(self.primary, "same", self.member)

    def test_deleting_files_removes_unused_attachments(self):
        """Delete the attachment of a deleted file or line.

        Python-only test, trigger P10 (limitation L-09): the fixture encodes
        files and builds the users of the engagement.
        """
        line_file = self._file(self.primary, "removed", self.member)
        attachment = line_file.attachment_id
        line_file.with_user(self.responsible).unlink()
        self.assertFalse(attachment.exists())
        attachment = self._file(self.primary, "with line", self.member).attachment_id
        self.primary.with_user(self.responsible).unlink()
        self.assertFalse(attachment.exists())

    def test_line_accepts_only_its_item_type(self):
        """Refuse a master item of another type on a line.

        Python-only test, trigger P10 (limitation L-09): the fixture encodes
        files and builds the users of the engagement.
        """
        master = self.permanent.data_collection_id
        for model in ("primary", "current"):
            with self.assertRaises(ValidationError):
                self.env["general_audit_ws_f5a3cee.%s" % model].create(
                    {
                        "worksheet_id": self.worksheet.id,
                        "data_collection_id": master.id,
                        "description": "wrong type",
                    }
                )

    def test_populate_reports_skipped_items(self):
        """Post the items Populate does not add because of their name.

        Python-only test, trigger P10 (limitation L-09): the fixture encodes
        files and builds the users of the engagement.
        """
        line = self.worksheet.detail_ids.line_ids[0]
        self.env["general_audit_data_collection"].create(
            {
                "name": line.name,
                "code": "0-RULES-SKIP",
                "type": "account_type",
                "account_type_id": line.detail_id.account_client_type_id.id,
                "category_id": line.category_id.id,
            }
        )
        self.worksheet.with_user(self.responsible).action_populate_details()
        body = self.worksheet.message_ids[0].body
        self.assertIn("Populate did not add", body)
        self.assertIn(line.name, body)

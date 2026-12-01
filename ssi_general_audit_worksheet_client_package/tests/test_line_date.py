# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from datetime import date, datetime
from unittest.mock import patch

from odoo_yaml_test import YamlTransactionCase

from odoo import fields
from odoo.tests import tagged

from .ui_fixture import create_populate_worksheet

# 23:00 UTC is already the next day for the verifier in Jakarta.
FIRST_MOMENT = datetime(2026, 3, 1, 23, 0, 0)
FIRST_DAY = date(2026, 3, 2)
SECOND_MOMENT = datetime(2026, 4, 10, 3, 0, 0)
SECOND_DAY = date(2026, 4, 10)
MANUAL_DAY = date(2026, 1, 15)


@tagged("post_install", "-at_install")
class TestLineDate(YamlTransactionCase):
    """Date of the Data Collection lines taken from the verification."""

    def setUp(self):
        """Create an open worksheet and a verifier in Jakarta."""
        super().setUp()
        self.worksheet = create_populate_worksheet(self.env, "F5A3CEE-DATE")
        self.worksheet.action_populate_details()
        self.verifier = self.env["res.users"].create(
            {
                "name": "Date verifier",
                "login": "date_verifier",
                "tz": "Asia/Jakarta",
            }
        )

    def _create_lines(self):
        """Create one Primary, one Current File and one data line.

        :return: the three lines
        :rtype: list
        """
        values = {"worksheet_id": self.worksheet.id}
        return [
            self.env["general_audit_ws_f5a3cee.primary"].create(
                dict(values, description="Date primary")
            ),
            self.env["general_audit_ws_f5a3cee.current"].create(
                dict(values, description="Date current")
            ),
            self.env["general_audit_ws_f5a3cee.detail_line"].create(
                {"detail_id": self.worksheet.detail_ids[:1].id, "name": "Date data"}
            ),
        ]

    def _create_attachment(self, name):
        """Create an attachment with its own content.

        :param str name: name and content of the attachment
        :return: the attachment
        :rtype: recordset
        """
        return self.env["ir.attachment"].create(
            {"name": name, "raw": name.encode("utf-8")}
        )

    def _add_file(self, line, name):
        """Add a draft file to a line.

        :param line: Primary, Current File or data line
        :param str name: name of the file
        :return: the file
        :rtype: recordset
        """
        return self.env["general_audit_ws_f5a3cee.line_file"].create(
            {
                line._file_inverse_name: line.id,
                "attachment_id": self._create_attachment(name).id,
            }
        )

    def _verify(self, record, moment):
        """Verify a file as the verifier at a given moment.

        :param record: line file or repository file
        :param datetime moment: UTC time of the verification
        """
        with patch.object(fields.Datetime, "now", return_value=moment):
            record.with_user(self.verifier).sudo().action_verify()

    def test_date_of_a_line_follows_its_files(self):
        """Date a line with its latest verification only.

        Python-only test, trigger P6 (limitation L-16): the time of each
        verification must be fixed.
        """
        for line in self._create_lines():
            line.write({"date": MANUAL_DAY})
            first = self._add_file(line, "%s first" % line._name)
            second = self._add_file(line, "%s second" % line._name)
            self.assertEqual(line.date, MANUAL_DAY, "draft upload")

            self._verify(first, FIRST_MOMENT)
            self.assertEqual(line.date, FIRST_DAY, "verifier time zone")
            self._verify(second, SECOND_MOMENT)
            self.assertEqual(line.date, SECOND_DAY, "latest verification")

            self._add_file(line, "%s third" % line._name)
            self.assertEqual(line.date, SECOND_DAY, "later draft upload")
            second.action_unverify()
            self.assertEqual(line.date, FIRST_DAY, "remaining file")
            first.action_unverify()
            self.assertFalse(line.date, "no verified file")

    def test_date_kept_for_files_without_verification_date(self):
        """Keep the date when the verified files carry no verification date.

        Python-only test, trigger P6 (limitation L-16): the time of the
        verification must be fixed.
        """
        for line in self._create_lines():
            line.write({"date": MANUAL_DAY})
            old = self._add_file(line, "%s old" % line._name)
            old._system_write({"state": "verified"})
            new = self._add_file(line, "%s new" % line._name)

            self._verify(new, SECOND_MOMENT)
            self.assertEqual(line.date, SECOND_DAY)
            new.action_unverify()
            self.assertEqual(line.date, SECOND_DAY, "undated file remains")
            old.action_unverify()
            self.assertFalse(line.date)

    def _get_permanent_line(self, worksheet):
        """Return the line of the Permanent File item of the tour fixture.

        :param worksheet: ``general_audit_ws_f5a3cee`` record
        :return: the line
        :rtype: recordset
        """
        return worksheet.permanent_ids.filtered(
            lambda line: line.data_collection_id.code == "0-TOUR-PF"
        )[:1]

    def _add_item(self, line, name):
        """Add a draft file to the repository of a line.

        :param line: Permanent File line
        :param str name: name of the file
        :return: the repository file
        :rtype: recordset
        """
        return self.env["client_permanent_file.item"].create(
            {
                "file_id": line.permanent_file_id.id,
                "attachment_id": self._create_attachment(name).id,
                "date_start": "2026-01-01",
            }
        )

    def _create_next_worksheet(self):
        """Create the worksheet of the next audit of the same client.

        :return: the opened and populated worksheet
        :rtype: recordset
        """
        admin = self.env.ref("base.user_admin")
        audit = self.worksheet.general_audit_id
        next_audit = (
            self.env["general_audit"]
            .with_user(admin)
            .create(
                {
                    "title": "Next audit",
                    "partner_id": audit.partner_id.id,
                    "accountant_id": audit.accountant_id.id,
                    "account_type_set_id": audit.account_type_set_id.id,
                    "financial_accounting_standard_id": (
                        audit.financial_accounting_standard_id.id
                    ),
                    "date_start": "2027-01-01",
                    "date_end": "2027-12-31",
                    "need_interim": False,
                    "need_previous": False,
                    "num_of_consecutive_audit_firm": 2,
                    "num_of_consecutive_audit_accountant": 2,
                }
            )
        )
        next_audit.action_open()
        mapping = (
            self.env["client_account_mapping"]
            .with_user(admin)
            .create({"general_audit_id": next_audit.id})
        )
        self.assertTrue(mapping)
        worksheet = (
            self.env["general_audit_ws_f5a3cee"]
            .with_user(admin)
            .create(
                {
                    "general_audit_id": next_audit.id,
                    "type_id": self.worksheet.type_id.id,
                }
            )
        )
        worksheet.action_open()
        worksheet.action_populate_details()
        return worksheet

    def test_permanent_date_follows_the_repository(self):
        """Date Permanent File lines with the original verification.

        Python-only test, trigger P6 (limitation L-16): the time of each
        verification must be fixed.
        """
        line = self._get_permanent_line(self.worksheet)
        line.write({"date": MANUAL_DAY})
        first = self._add_item(line, "permanent first")
        self.assertEqual(line.date, MANUAL_DAY, "draft upload")
        self._verify(first, FIRST_MOMENT)
        self.assertEqual(line.date, FIRST_DAY, "verification from the repository")

        later = self._get_permanent_line(self._create_next_worksheet())
        self.assertEqual(later.date, FIRST_DAY, "populated after verification")

        second = self._add_item(line, "permanent second")
        self.assertEqual(line.date, FIRST_DAY, "later draft upload")
        self._verify(second, SECOND_MOMENT)
        self.assertEqual(line.date, SECOND_DAY)
        self.assertEqual(later.date, SECOND_DAY)

        second.action_retire("Not used anymore", "2026-12-31")
        self.assertEqual(line.date, SECOND_DAY)
        self.assertEqual(later.date, FIRST_DAY, "retired before the next period")
        second.action_unretire()
        self.assertEqual(later.date, SECOND_DAY, "retirement cancelled")

        newer = second.action_replace(
            self._create_attachment("permanent newer").id, "2027-01-01"
        )
        self.assertEqual(later.date, FIRST_DAY, "replaced from the next period")
        newer.action_void("Wrong file")
        self.assertEqual(later.date, SECOND_DAY)

        later.worksheet_id.general_audit_id.write(
            {"date_start": "2025-01-01", "date_end": "2025-12-31"}
        )
        self.assertFalse(later.date, "no file applies to the new dates")

        second.action_void("Wrong file")
        self.assertEqual(line.date, FIRST_DAY, "remaining verified file")
        first.action_void("Wrong file")
        self.assertFalse(line.date, "no verified file")

    def test_permanent_date_frozen_after_confirm(self):
        """Keep the date of a confirmed worksheet until it is rejected.

        Python-only test, trigger P6 (limitation L-16): the time of the
        verification must be fixed.
        """
        admin = self.env.ref("base.user_admin")
        line = self._get_permanent_line(self.worksheet)
        item = self._add_item(line, "permanent frozen")
        self._verify(item, FIRST_MOMENT)
        conclusion = self.env["general_audit_worksheet_conclusion"].create(
            {
                "name": "Date complete",
                "code": "/",
                "type_id": self.worksheet.type_id.id,
            }
        )
        worksheet = self.worksheet.with_user(admin).with_context(
            bypass_policy_check=True
        )
        worksheet.write({"conclusion_id": conclusion.id, "conclusion": "Complete."})
        worksheet.action_confirm()
        self.assertEqual(self.worksheet.state, "confirm")
        item.action_void("Wrong file")
        self.assertEqual(line.date, FIRST_DAY, "confirmed worksheet")

        self.env["base"].flush()
        self.env["base"].invalidate_cache()
        worksheet.action_reject_approval()
        self.assertEqual(self.worksheet.state, "reject")
        self.assertFalse(line.date, "live again after reject")

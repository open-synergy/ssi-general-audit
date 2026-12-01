# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

import importlib.util
import os
from datetime import date, datetime

from odoo_yaml_test import YamlTransactionCase

from odoo.modules.module import get_module_path
from odoo.tests import tagged

from .ui_fixture import create_populate_worksheet

MODULE = "ssi_general_audit_worksheet_client_package"


@tagged("post_install", "-at_install")
class TestMigration140112LineFile(YamlTransactionCase):
    """Creation of the line files by migration 14.0.1.12.0."""

    def setUp(self):
        """Create lines of the three kinds and rebuild the old data.

        Before the migration a line only had attachments and a completion
        set by hand, which can no longer be written through the ORM, so
        both are added through SQL.
        """
        super().setUp()
        self.worksheet = create_populate_worksheet(self.env, "F5A3CEE-LINE-FILE")
        self.worksheet.action_populate_details()
        detail = self.worksheet.detail_ids[:1]
        primary = self.env["general_audit_ws_f5a3cee.primary"]
        current = self.env["general_audit_ws_f5a3cee.current"]
        data_line = self.env["general_audit_ws_f5a3cee.detail_line"]
        values = {"worksheet_id": self.worksheet.id}
        self.lines = {
            "primary_done": primary.create(dict(values, description="Primary done")),
            "primary_open": primary.create(dict(values, description="Primary open")),
            "current_done": current.create(dict(values, description="Current done")),
            "current_manual": current.create(
                dict(values, description="Current manual")
            ),
            "current_empty": current.create(dict(values, description="Current empty")),
            "data_done": data_line.create(
                {"detail_id": detail.id, "name": "Data done"}
            ),
            "data_open": data_line.create(
                {"detail_id": detail.id, "name": "Data open"}
            ),
        }
        self.first = self._create_attachment("first")
        self.second = self._create_attachment("second")
        self.env["base"].flush()
        for key in ("primary_done", "current_done", "current_manual", "data_done"):
            self._complete(self.lines[key])
        self._link("primary", self.lines["primary_done"], self.first)
        self._link("primary", self.lines["primary_done"], self.second)
        self._link("primary", self.lines["primary_open"], self.first)
        self._link("current", self.lines["current_done"], self.first)
        self._link("detail_line", self.lines["data_done"], self.second)
        self._link("detail_line", self.lines["data_open"], self.second)
        self.env["base"].invalidate_cache()

    def _create_attachment(self, name):
        """Create an attachment linked to the worksheet.

        :param str name: suffix of the attachment name
        :return: the attachment
        :rtype: recordset
        """
        return self.env["ir.attachment"].create(
            {
                "name": "Old line evidence %s" % name,
                "type": "url",
                "url": "https://example.com/old-line/%s" % name,
                "res_model": "general_audit_ws_f5a3cee",
                "res_id": self.worksheet.id,
            }
        )

    def _complete(self, line):
        """Mark a line as completed through SQL.

        :param line: Primary, Current File or data line
        """
        # The table name comes from the model, never from data.
        self.env.cr.execute(
            "UPDATE %s SET complete_ok = TRUE WHERE id = %%s" % line._table,
            (line.id,),
        )

    def _link(self, kind, line, attachment):
        """Add an attachment to a line in the old relation table.

        :param str kind: ``primary``, ``current`` or ``detail_line``
        :param line: line of that kind
        :param attachment: attachment to link
        """
        # The names come from the test itself, never from data.
        query = (
            "INSERT INTO rel_ga_f5a3cee_%s_2_attachment "
            "(f5a3cee_%s_id, attachment_id) VALUES (%%s, %%s)"
        ) % (kind, kind)
        self.env.cr.execute(query, (line.id, attachment.id))

    def _load_script(self):
        """Load the post-migration script from its file.

        :return: the imported script module
        """
        path = os.path.join(
            get_module_path(MODULE),
            "migrations",
            "14.0.1.12.0",
            "post-20-line-files.py",
        )
        spec = importlib.util.spec_from_file_location("post_migrate_line_files", path)
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        return script

    def test_migration_creates_one_file_per_link(self):
        """Create the files once and keep every completion.

        Python-only test, trigger P10 (limitation L-11): the old data is
        written through SQL and the migration script must be imported from
        its file, which a YAML scenario cannot do.
        """
        script = self._load_script()
        script.migrate(self.env.cr, "14.0.1.11.0")
        script.migrate(self.env.cr, "14.0.1.11.0")
        self.env["base"].invalidate_cache()

        expected = {
            "primary_done": (
                True,
                [(self.first, "verified"), (self.second, "verified")],
            ),
            "primary_open": (False, [(self.first, "draft")]),
            "current_done": (True, [(self.first, "verified")]),
            "current_manual": (True, []),
            "current_empty": (False, []),
            "data_done": (True, [(self.second, "verified")]),
            "data_open": (False, [(self.second, "draft")]),
        }
        for key, (complete_ok, files) in expected.items():
            line = self.lines[key]
            self.assertEqual(line.complete_ok, complete_ok, key)
            self.assertEqual(
                sorted((item.attachment_id.id, item.state) for item in line.file_ids),
                sorted((attachment.id, state) for attachment, state in files),
                key,
            )
            self.assertEqual(
                sorted(line.attachment_ids.ids),
                sorted(attachment.id for attachment, _state in files),
                key,
            )
            self.assertFalse(line.file_ids.mapped("verified_by_id"), key)
            for item in line.file_ids:
                self.assertEqual(item.worksheet_id, self.worksheet, key)

    def _add_verified_file(self, line, attachment, moment):
        """Add a verified file to a line, keeping the date of the line.

        :param line: Primary, Current File or data line
        :param attachment: attachment of the file
        :param moment: time of the verification, may be ``None``
        """
        item = self.env["general_audit_ws_f5a3cee.line_file"].create(
            {line._file_inverse_name: line.id, "attachment_id": attachment.id}
        )
        item._system_write({"state": "verified", "verified_date": moment})

    def _set_date_by_sql(self, line, value):
        """Set the date of a line through SQL.

        :param line: line of any kind
        :param value: date, or ``None`` to empty it
        """
        # The table name comes from the model, never from data.
        self.env.cr.execute(
            "UPDATE %s SET date = %%s WHERE id = %%s" % line._table,
            (value, line.id),
        )

    def test_migration_fills_empty_dates_only(self):
        """Fill empty dates from dated verifications, keep the others.

        Python-only test, trigger P10 (limitation L-11): the old data is
        written through SQL and the migration script must be imported from
        its file, which a YAML scenario cannot do.
        """
        moment = datetime(2026, 5, 20, 3, 0, 0)
        empty = self.lines["current_empty"]
        filled = self.lines["current_manual"]
        undated = self.lines["primary_open"]
        self._add_verified_file(empty, self.first, moment)
        self._add_verified_file(filled, self.first, moment)
        self._add_verified_file(undated, self.second, None)

        permanent = self.worksheet.permanent_ids.filtered(
            lambda line: line.data_collection_id.code == "0-TOUR-PF"
        )[:1]
        # A repository document only takes an attachment without a record.
        evidence = self.env["ir.attachment"].create(
            {"name": "Permanent File evidence", "datas": "UGVybWFuZW50"}
        )
        item = self.env["client_permanent_file.item"].create(
            {
                "file_id": permanent.permanent_file_id.id,
                "attachment_id": evidence.id,
                "date_start": "2026-01-01",
            }
        )
        item._system_write({"state": "verified", "verified_date": moment})
        self.env["base"].flush()
        self._set_date_by_sql(empty, None)
        self._set_date_by_sql(filled, date(2026, 1, 15))
        self._set_date_by_sql(permanent, None)
        self.env.cr.execute(
            "UPDATE general_audit_ws_f5a3cee_permanent "
            "SET date_follows_files = NULL WHERE id = %s",
            (permanent.id,),
        )
        self.env["base"].invalidate_cache()

        script = self._load_script()
        script.migrate(self.env.cr, "14.0.1.11.0")
        script.migrate(self.env.cr, "14.0.1.11.0")
        self.env["base"].invalidate_cache()

        self.assertEqual(empty.date, date(2026, 5, 20))
        self.assertEqual(filled.date, date(2026, 1, 15))
        self.assertFalse(undated.date)
        self.assertEqual(permanent.date, date(2026, 5, 20))
        self.assertTrue(permanent.date_follows_files)

# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

import base64
import importlib.util
import os
from datetime import date

from odoo_yaml_test import YamlTransactionCase

from odoo.modules.module import get_module_path
from odoo.tests import tagged

from .ui_fixture import create_open_general_audit

MODULE = "ssi_general_audit_worksheet_client_package"


@tagged("post_install", "-at_install")
class TestMigration140112Permanent(YamlTransactionCase):
    """Move of the Permanent File attachments by migration 14.0.1.12.0."""

    def setUp(self):
        """Build Permanent File lines in the layout before the repository.

        Five worksheets of one client, from 2023 to 2026, hold files on the
        same master item.  Each line is created with its master item, then the
        attachments, completion and worksheet state are set through SQL and
        the repository is removed, as before the repository existed.  The
        test transaction rolls everything back.
        """
        super().setUp()
        self.master = self.env["general_audit_data_collection"].create(
            {
                "name": "Migration permanent item",
                "code": "MIG-PF-14",
                "type": "permanent_file",
                "category_id": self.env.ref(
                    "%s.general_audit_data_collection_category_1_ffbc1f1d" % MODULE
                ).id,
            }
        )
        self.client = False
        self.lines = {}
        for key, year, state, completed, contents in (
            ("2023", 2023, "done", True, "AB"),
            ("2024", 2024, "done", False, "A"),
            ("2025", 2025, "done", True, "AE"),
            ("2025_confirm", 2025, "confirm", False, "AD"),
            ("2026", 2026, "open", True, "AC"),
        ):
            self.lines[key] = self._create_old_line(
                key, year, state, completed, contents
            )

    def _create_old_line(self, key, year, state, completed, contents):
        """Create one worksheet with an old Permanent File line.

        :param str key: unique suffix of the records
        :param int year: calendar year audited
        :param str state: state of the worksheet
        :param bool completed: completion of the line
        :param str contents: one letter per attached document
        :return: the line
        :rtype: recordset
        """
        admin = self.env.ref("base.user_admin")
        audit = create_open_general_audit(self.env, "MIG14-%s" % key)
        if not self.client:
            self.client = audit.partner_id
        audit.sudo().write(
            {
                "partner_id": self.client.id,
                "date_start": date(year, 1, 1),
                "date_end": date(year, 12, 31),
            }
        )
        worksheet = (
            self.env["general_audit_ws_f5a3cee"]
            .with_user(admin)
            .create(
                {
                    "general_audit_id": audit.id,
                    "type_id": self.env.ref("%s.worksheet_type_f5a3cee" % MODULE).id,
                }
            )
        )
        attachments = self.env["ir.attachment"]
        for content in contents:
            attachments |= attachments.create(
                {
                    "name": "mig14_%s_%s.txt" % (content, key),
                    "datas": base64.b64encode(content.encode()),
                    "res_model": "general_audit_ws_f5a3cee",
                    "res_id": worksheet.id,
                }
            )
        line = self.env["general_audit_ws_f5a3cee.permanent"].create(
            {
                "worksheet_id": worksheet.id,
                "data_collection_id": self.master.id,
                "description": "Old line %s" % key,
            }
        )
        self.env["base"].flush()
        for attachment in attachments:
            self.env.cr.execute(
                """
                INSERT INTO rel_ga_f5a3cee_permanent_2_attachment
                    (f5a3cee_permanent_id, attachment_id)
                VALUES (%s, %s)
                """,
                (line.id, attachment.id),
            )
        self.env.cr.execute(
            """
            UPDATE general_audit_ws_f5a3cee_permanent
            SET permanent_file_id = NULL, complete_ok = %s
            WHERE id = %s
            """,
            (completed, line.id),
        )
        self.env.cr.execute(
            "DELETE FROM client_permanent_file WHERE data_collection_id = %s",
            (self.master.id,),
        )
        self.env.cr.execute(
            "UPDATE general_audit_ws_f5a3cee SET state = %s WHERE id = %s",
            (state, worksheet.id),
        )
        self.env.cr.execute(
            "UPDATE general_audit_worksheet SET state = %s WHERE id = %s",
            (state, worksheet.worksheet_id.id),
        )
        self.env.clear()
        return line

    def _migrate(self, stage="post"):
        """Run one migration script and forget the cached values.

        :param str stage: ``pre`` or ``post``
        """
        path = os.path.join(
            get_module_path(MODULE),
            "migrations",
            "14.0.1.12.0",
            "%s-10-permanent-%s.py" % (stage, {"pre": "lines", "post": "files"}[stage]),
        )
        spec = importlib.util.spec_from_file_location(
            "%s_migrate_permanent" % stage, path
        )
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        self.env["base"].flush()
        script.migrate(self.env.cr, "14.0.1.11.0")
        self.env.clear()

    def _create_unmastered_line(self, worksheet, description, date=None, done=False):
        """Insert a Permanent File line without master item.

        :param worksheet: worksheet of the line
        :param str description: description of the line
        :param date date: date of the line, or ``None``
        :param bool done: completion of the line
        :return: id of the new line
        :rtype: int
        """
        self.env.cr.execute(
            """
            INSERT INTO general_audit_ws_f5a3cee_permanent
                (worksheet_id, category_id, description, date, complete_ok)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id
            """,
            (worksheet.id, self.master.category_id.id, description, date, done),
        )
        return self.env.cr.fetchone()[0]

    def _get_files(self):
        """Return the files of the client by the content of their document.

        :return: file record per content letter
        :rtype: dict
        """
        items = self.env["client_permanent_file.item"].search(
            [("file_id.partner_id", "=", self.client.id)]
        )
        return {
            base64.b64decode(item.attachment_id.datas).decode(): item for item in items
        }

    def test_migration_moves_files_and_archives(self):
        """Create one file per content, archive closed lines, run twice.

        Python-only test, trigger P10 (limitation L-11): the old data is
        written through SQL and the migration script must be imported from
        its file, which a YAML scenario cannot do.
        """
        originals = {key: line.attachment_ids.ids for key, line in self.lines.items()}
        self._migrate()
        files = self._get_files()
        ids = sorted(item.id for item in files.values())
        attachment_count = self.env["ir.attachment"].search_count(
            [("name", "=like", "mig14_%")]
        )
        self._migrate()
        files = self._get_files()
        self.assertEqual(sorted(item.id for item in files.values()), ids)
        self.assertEqual(
            self.env["ir.attachment"].search_count([("name", "=like", "mig14_%")]),
            attachment_count,
        )

        self.assertEqual(sorted(files), ["A", "B", "C", "D", "E"])
        expected = {
            "A": ("verified", date(2023, 1, 1), False),
            "B": ("verified", date(2023, 1, 1), date(2023, 12, 31)),
            "C": ("draft", date(2026, 1, 1), False),
            "D": ("draft", date(2025, 1, 1), False),
            "E": ("verified", date(2025, 1, 1), False),
        }
        for content, values in expected.items():
            item = files[content]
            self.assertEqual(
                (item.state, item.date_start, item.date_end), values, content
            )
            self.assertFalse(item.verified_by_id)
            self.assertEqual(item.attachment_id.res_model, item._name)

        snapshots = {
            "2023": ("AB", True),
            "2024": ("A", False),
            "2025": ("AE", True),
            "2025_confirm": ("AD", False),
        }
        for key, (contents, completed) in snapshots.items():
            line = self.lines[key].browse(self.lines[key].id)
            self.assertTrue(line.snapshot_taken, key)
            self.assertEqual(
                line.snapshot_item_ids,
                files["A"].browse([files[content].id for content in contents]),
                key,
            )
            self.assertEqual(line.complete_ok, completed, key)

        open_line = self.lines["2026"].browse(self.lines["2026"].id)
        self.assertFalse(open_line.snapshot_taken)
        self.assertEqual(
            sorted(open_line.item_ids.ids),
            sorted(files[content].id for content in "ACDE"),
        )
        self.assertFalse(open_line.complete_ok)
        for key, line in self.lines.items():
            line = line.browse(line.id)
            self.assertEqual(line.permanent_file_id.partner_id, self.client, key)
            self.assertEqual(line.attachment_ids.ids, originals[key], key)
            self.assertEqual(
                set(line.attachment_ids.mapped("res_model")),
                {"general_audit_ws_f5a3cee"},
                key,
            )

    def test_migration_without_old_data(self):
        """Do nothing when no line is waiting for a repository.

        Python-only test, trigger P10 (limitation L-11): the migration
        script must be imported from its file, which ``EVAL:`` cannot do.
        """
        self._migrate()
        count = self.env["client_permanent_file.item"].search_count([])
        self._migrate()
        self.assertEqual(self.env["client_permanent_file.item"].search_count([]), count)

    def test_pre_migration_moves_or_removes_unmastered_lines(self):
        """Move filled lines to Current File, remove empty ones, run twice.

        Python-only test, trigger P10 (limitation L-11): lines without a
        master item can only be written through SQL, after dropping the
        constraint, and the migration script must be imported from its file.
        The test transaction restores the constraint.
        """
        worksheet = self.lines["2026"].worksheet_id
        mastered_ids = sorted(line.id for line in self.lines.values())
        orphan = self.env["ir.attachment"].create(
            {"name": "mig14_orphan.txt", "datas": base64.b64encode(b"orphan")}
        )
        self.env["base"].flush()
        self.env.cr.execute(
            """
            ALTER TABLE general_audit_ws_f5a3cee_permanent
                ALTER COLUMN data_collection_id DROP NOT NULL
            """
        )
        dated_id = self._create_unmastered_line(
            worksheet, "Unmastered dated", date=date(2026, 3, 31)
        )
        done_id = self._create_unmastered_line(worksheet, "Unmastered done", done=True)
        attached_id = self._create_unmastered_line(worksheet, "Unmastered attached")
        empty_id = self._create_unmastered_line(worksheet, "Unmastered empty")
        self.env.cr.execute(
            """
            INSERT INTO rel_ga_f5a3cee_permanent_2_attachment
                (f5a3cee_permanent_id, attachment_id)
            VALUES (%s, %s)
            """,
            (attached_id, orphan.id),
        )
        before = worksheet.current_ids

        self._migrate("pre")
        self._migrate("pre")

        permanent = self.env["general_audit_ws_f5a3cee.permanent"]
        removed = permanent.browse([dated_id, done_id, attached_id, empty_id])
        self.assertFalse(removed.exists())
        self.assertEqual(
            sorted(permanent.browse(mastered_ids).exists().ids), mastered_ids
        )
        moved = {
            line.description: line
            for line in worksheet.browse(worksheet.id).current_ids - before
        }
        self.assertEqual(
            sorted(moved),
            ["Unmastered attached", "Unmastered dated", "Unmastered done"],
        )
        self.assertEqual(moved["Unmastered dated"].date, date(2026, 3, 31))
        self.assertFalse(moved["Unmastered dated"].complete_ok)
        self.assertTrue(moved["Unmastered done"].complete_ok)
        for line in moved.values():
            self.assertEqual(line.category_id, self.master.category_id)
            self.assertFalse(line.data_collection_id)
        attachment = orphan.browse(orphan.id)
        self.assertEqual(moved["Unmastered attached"].attachment_ids, attachment)
        self.assertEqual(attachment.res_model, "general_audit_ws_f5a3cee")
        self.assertEqual(attachment.res_id, worksheet.id)
        values = {"worksheet_id": worksheet.id, "description": "After migration"}
        self.assertGreater(
            before.create(values).id, max(line.id for line in moved.values())
        )

    def test_pre_migration_without_permanent_table(self):
        """Do nothing on a database that never had the Permanent File table.

        Python-only test, trigger P10 (limitation L-11): the table is
        renamed through SQL and the migration script must be imported from
        its file.  The test transaction restores the name.
        """
        self.env["base"].flush()
        self.env.cr.execute(
            """
            ALTER TABLE general_audit_ws_f5a3cee_permanent
                RENAME TO general_audit_ws_f5a3cee_permanent_absent
            """
        )
        count = self.env["general_audit_ws_f5a3cee.current"].search_count([])
        self._migrate("pre")
        self.assertEqual(
            self.env["general_audit_ws_f5a3cee.current"].search_count([]), count
        )
        self.env.cr.execute(
            """
            ALTER TABLE general_audit_ws_f5a3cee_permanent_absent
                RENAME TO general_audit_ws_f5a3cee_permanent
            """
        )

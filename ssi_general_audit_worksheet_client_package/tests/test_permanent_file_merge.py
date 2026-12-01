# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

import base64

from odoo_yaml_test import YamlTransactionCase

from odoo.tests import tagged

from .ui_fixture import create_open_general_audit


@tagged("post_install", "-at_install")
class TestPermanentFileMerge(YamlTransactionCase):
    """Test the repositories when two clients are merged."""

    def _create_file(self, repository, name):
        """Create a draft file with a fixed content in a repository.

        :param repository: ``client_permanent_file`` record
        :param str name: name of the attachment
        :return: the new ``client_permanent_file.item`` record
        :rtype: recordset
        """
        attachment = self.env["ir.attachment"].create(
            {"name": name, "datas": base64.b64encode(b"same content")}
        )
        return self.env["client_permanent_file.item"].create(
            {"file_id": repository.id, "attachment_id": attachment.id}
        )

    def test_merge_partners_keeps_every_file(self):
        """Merge two repositories of the same master item without loss.

        Python-only test, trigger P1 (limitation L-01): the scenario needs
        the repositories returned by ``_get_or_create`` to prove which one
        survives and where every file ends up.
        """
        audit = create_open_general_audit(self.env, "PF-MERGE-0001")
        source = audit.partner_id
        target = self.env["res.partner"].create(
            {"name": "PF Merge Target", "is_company": True}
        )
        master = self.env["general_audit_data_collection"].create(
            {
                "name": "PF merge item",
                "code": "/",
                "type": "permanent_file",
                "category_id": self.env.ref(
                    "ssi_general_audit_worksheet_client_package"
                    ".general_audit_data_collection_category_1_ffbc1f1d"
                ).id,
            }
        )
        repository = self.env["client_permanent_file"]
        target_repository = repository._get_or_create(target, master)
        source_repository = repository._get_or_create(source, master)
        target_file = self._create_file(target_repository, "target.txt")
        source_file = self._create_file(source_repository, "source.txt")
        source_file.with_user(self.env.ref("base.user_admin")).action_verify()
        self.assertFalse(target_repository.allowed_user_ids)

        self.env["base.partner.merge.automatic.wizard"]._merge(
            [source.id, target.id], target
        )

        self.assertFalse(source.exists())
        merged = repository.search(
            [("partner_id", "=", target.id), ("data_collection_id", "=", master.id)]
        )
        self.assertEqual(merged, target_repository)
        self.assertFalse(source_repository.exists())
        self.assertEqual(merged.item_ids, target_file | source_file)
        self.assertEqual(source_file.state, "verified")
        self.assertEqual(target_file.state, "draft")
        self.assertIn(audit.user_id, merged.allowed_user_ids)

# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo import _, models
from odoo.exceptions import UserError

# Writing any of these keys replaces the content of an attachment.
_CONTENT_KEYS = {"datas", "raw", "db_datas"}
# Writing any of these keys on a locked attachment is refused.
_LOCKED_KEYS = _CONTENT_KEYS | {"res_model", "res_id"}
# Writing any of these keys changes a draft file in the eyes of its readers.
_DRAFT_OWNER_KEYS = _LOCKED_KEYS | {"name"}


class IrAttachment(models.Model):
    # Extension of the attachment: the files of verified or archived Permanent
    # File items, and the files verified on a Data Collection line, cannot be
    # deleted or overwritten, and the checksum kept on an item follows the
    # content of its attachment.

    _name = "ir.attachment"
    _inherit = [
        "ir.attachment",
    ]

    def write(self, vals):
        """Protect files and keep the item checksum up to date.

        :param dict vals: values to write
        :return: result of the parent ``write``
        :rtype: bool
        :raises UserError: if a locked attachment would be overwritten
        :raises AccessError: if the attachment of a draft file is changed by
            someone who may not change that file
        """
        keys = set(vals)
        if keys & _LOCKED_KEYS:
            self._check_permanent_file_lock()
            self._check_line_file_lock()
        if keys & _DRAFT_OWNER_KEYS:
            self._check_draft_file_access()
        result = super().write(vals)
        if keys & _CONTENT_KEYS:
            self._sync_permanent_file_checksum()
        return result

    def unlink(self):
        """Refuse to delete locked Permanent File and line files.

        :return: result of the parent ``unlink``
        :rtype: bool
        :raises UserError: if an attachment is locked
        """
        self._check_permanent_file_lock()
        self._check_line_file_lock()
        return super().unlink()

    def _check_permanent_file_lock(self):
        """Refuse a change on attachments of locked Permanent File items.

        :raises UserError: if one of the attachments is locked
        """
        if not self:
            return
        Item = self.env["client_permanent_file.item"].sudo()
        item = Item.search(Item._get_locked_item_domain(self.ids), limit=1)
        if item:
            if item.state == "verified":
                problem = _("The file %s belongs to a verified Permanent File item")
            else:
                problem = _("The file %s belongs to an archived Permanent File item")
            error_message = (
                _(
                    """
Context: Change or delete an attachment
Database ID: %s
Problem: %s
Solution: Replace or void the item instead of changing its file
"""
                )
                % (item.attachment_id.id, problem % item.name)
            )
            raise UserError(error_message)

    def _check_line_file_lock(self):
        """Refuse a change on attachments verified on a Data Collection line.

        :raises UserError: if one of the attachments is locked
        """
        if not self:
            return
        item = (
            self.env["general_audit_ws_f5a3cee.line_file"]
            .sudo()
            .search(
                [("attachment_id", "in", self.ids), ("state", "=", "verified")],
                limit=1,
            )
        )
        if item:
            error_message = (
                _(
                    """
Context: Change or delete an attachment
Database ID: %s
Problem: The file %s is verified on a Data Collection line
Solution: Cancel the verification of the file first
"""
                )
                % (item.attachment_id.id, item.name)
            )
            raise UserError(error_message)

    def _check_draft_file_access(self):
        """Allow changes on attachments of draft files to their owners.

        A draft Permanent File document and a draft file of a line may only be
        changed by the uploader, a validator or a reviewer.

        :raises AccessError: if the user may not change one of those files
        """
        if not self or self.env.su:
            return
        domain = [("attachment_id", "in", self.ids), ("state", "=", "draft")]
        for model in (
            "client_permanent_file.item",
            "general_audit_ws_f5a3cee.line_file",
        ):
            self.env[model].sudo().search(domain).sudo(False)._check_change_access()

    def _sync_permanent_file_checksum(self):
        """Copy the new checksum to the Permanent File items of the files."""
        if not self:
            return
        items = (
            self.env["client_permanent_file.item"]
            .sudo()
            .search([("attachment_id", "in", self.ids)])
        )
        items._sync_checksum()

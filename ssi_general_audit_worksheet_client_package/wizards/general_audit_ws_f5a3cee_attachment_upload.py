# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo import _, fields, models
from odoo.exceptions import UserError


class GeneralAuditWSf5a3ceeAttachmentUpload(models.TransientModel):
    """Upload files to a line of the Data Collection worksheet (f5a3cee).

    Opened from a button in the list of a data line, a Permanent File line,
    a Current File line or a Primary line.  Each uploaded file becomes a draft
    file of the line and is linked to the worksheet record itself.

    On a Permanent File line each file becomes a draft document of the
    repository of the client instead, valid from the first day of the audit
    period.
    """

    _name = "general_audit_ws_f5a3cee_attachment_upload"
    _description = "Data Collection (f5a3cee) - Upload Attachment"

    attachment_ids = fields.Many2many(
        string="Files",
        comodel_name="ir.attachment",
        relation="rel_ga_f5a3cee_attachment_upload_2_attachment",
        column1="wizard_id",
        column2="attachment_id",
        help="Files to attach to the line.",
    )

    def _get_line(self):
        """Return the line the wizard was opened from.

        :return: the data line, file line or Primary line
        :rtype: recordset
        :raises UserError: if the line is not saved yet
        """
        self.ensure_one()
        context = self.env.context
        model = context.get("active_model")
        res_id = context.get("active_id")
        if model not in (
            "general_audit_ws_f5a3cee.detail_line",
            "general_audit_ws_f5a3cee.permanent",
            "general_audit_ws_f5a3cee.current",
            "general_audit_ws_f5a3cee.primary",
        ):
            raise UserError(_("This wizard must be opened from a data line."))
        line = self.env[model].browse(res_id).exists()
        if not line:
            raise UserError(_("Save the line first, then upload the files."))
        return line

    def action_submit(self):
        """Add the uploaded files to the line.

        On a Permanent File line the files are added to its repository as
        drafts.  On any other line each file becomes a draft file of the
        line; a file the line already holds is skipped.

        :return: action closing the wizard
        :rtype: dict
        """
        self.ensure_one()
        line = self._get_line()
        if not self.attachment_ids:
            return {"type": "ir.actions.act_window_close"}
        if line._name == "general_audit_ws_f5a3cee.permanent":
            self._upload_to_repository(line)
        else:
            self._upload_to_line(line)
        return {"type": "ir.actions.act_window_close"}

    def _upload_to_line(self, line):
        """Create one draft file per uploaded file on a line.

        The files are created as the current user, so only a user who may
        change the worksheet can add them.

        :param line: Primary, Current File or data line
        """
        self.ensure_one()
        line.check_access_rights("write")
        line.check_access_rule("write")
        existing = line.sudo().file_ids.mapped("attachment_id")
        vals_list = [
            {line._file_inverse_name: line.id, "attachment_id": attachment.id}
            for attachment in self.attachment_ids
            if attachment.id not in existing.ids
        ]
        if vals_list:
            self.env["general_audit_ws_f5a3cee.line_file"].create(vals_list)

    def _upload_to_repository(self, line):
        """Create one draft document per uploaded file in the repository.

        The documents are created as the current user, so only a user who
        may access the repository can add them.

        :param line: Permanent File line
        :raises UserError: if the worksheet is not On Progress or the line
            has no repository
        """
        self.ensure_one()
        line.check_access_rights("write")
        line.check_access_rule("write")
        if not line.sudo().permanent_file_id:
            line._raise_user_error(
                _("Upload a Permanent File document"),
                _("The line has no repository"),
                _("Choose a Data Collection item of type Permanent File"),
            )
        worksheet = line.worksheet_id
        if worksheet.state != "open":
            raise UserError(
                _(
                    """
Context: Upload a Permanent File document
Database ID: %s
Problem: The worksheet is not On Progress
Solution: Upload the files while the worksheet is On Progress
"""
                )
                % (worksheet.id,)
            )
        self.env["client_permanent_file.item"].create(
            [
                {
                    "file_id": line.sudo().permanent_file_id.id,
                    "attachment_id": attachment.id,
                    "date_start": worksheet.date_start,
                }
                for attachment in self.attachment_ids
            ]
        )

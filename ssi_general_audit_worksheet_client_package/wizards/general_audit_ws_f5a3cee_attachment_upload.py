# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.misc import format_date


class GeneralAuditWSf5a3ceeAttachmentUpload(models.TransientModel):
    """Upload files to a line of the Data Collection worksheet (f5a3cee).

    Opened from a button in the list of a data line, a Permanent File line,
    a Current File line or a Primary line.  Each uploaded file becomes a draft
    file of the line and is linked to the worksheet record itself.

    On a Permanent File line each file becomes a draft document of the
    repository of the client instead, valid from the day chosen in
    ``date_start``, the first day of the audit period by default.
    """

    _name = "general_audit_ws_f5a3cee_attachment_upload"
    _description = "Data Collection (f5a3cee) - Upload Attachment"

    @api.model
    def _default_is_permanent(self):
        """Tell whether the wizard is opened from a Permanent File line.

        :rtype: bool
        """
        return (
            self.env.context.get("active_model") == "general_audit_ws_f5a3cee.permanent"
        )

    @api.model
    def _default_date_start(self):
        """Propose the first day of the audit period of a Permanent File line.

        :return: start date of the worksheet of the line, ``False`` for any
            other line
        :rtype: datetime.date
        """
        if not self._default_is_permanent():
            return False
        line = self.env["general_audit_ws_f5a3cee.permanent"].browse(
            self.env.context.get("active_id")
        )
        return line.exists().worksheet_id.date_start

    is_permanent = fields.Boolean(
        string="Permanent File Line",
        default=lambda self: self._default_is_permanent(),
        help="The wizard is opened from a Permanent File line.",
    )
    date_start = fields.Date(
        string="Valid From",
        default=lambda self: self._default_date_start(),
        help=(
            "First day the uploaded documents apply. It cannot be after the "
            "last day of the audit period."
        ),
    )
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
        self._release_own_attachments()
        if line._name == "general_audit_ws_f5a3cee.permanent":
            self._upload_to_repository(line)
        else:
            self._upload_to_line(line)
        return {"type": "ir.actions.act_window_close"}

    def _release_own_attachments(self):
        """Detach the files that Odoo linked to this upload window.

        Files chosen after a refused Submit are linked to the saved wizard.
        Without a record again, they are linked to their target like any new
        upload.  Files of other records or other users are left untouched.
        """
        self.ensure_one()
        own = self.attachment_ids.sudo().filtered(
            lambda attachment: attachment.res_model == self._name
            and attachment.res_id == self.id
            and not attachment.res_field
            and attachment.create_uid == self.env.user
        )
        own.write({"res_id": 0})

    def _upload_to_line(self, line):
        """Create one draft file per uploaded file on a line.

        The files are created as the current user, so the record rules of
        the files decide who may add them.  The audit team may, although it
        only reads the line.

        :param line: Primary, Current File or data line
        """
        self.ensure_one()
        line.check_access_rights("write")
        line.check_access_rule("read")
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
        may access the repository can add them.  They are valid from
        ``date_start``, or from the first day of the audit period when it is
        empty.

        :param line: Permanent File line
        :raises UserError: if the worksheet is not On Progress, the line
            has no repository or ``date_start`` is after the audit period
        """
        self.ensure_one()
        line.check_access_rights("write")
        line.check_access_rule("read")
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
Problem: The Data Collection is not On Progress
Solution: Upload the files while the Data Collection is On Progress
"""
                )
                % (worksheet.id,)
            )
        date_start = self.date_start or worksheet.date_start
        self._check_date_start(date_start, worksheet)
        self.env["client_permanent_file.item"].create(
            [
                {
                    "file_id": line.sudo().permanent_file_id.id,
                    "attachment_id": attachment.id,
                    "date_start": date_start,
                }
                for attachment in self.attachment_ids
            ]
        )

    def _check_date_start(self, date_start, worksheet):
        """Require the documents to apply before the audit period ends.

        A document starting later would not appear on the line.

        :param date_start: first day the uploaded documents apply
        :param worksheet: Data Collection worksheet of the line
        :raises UserError: if ``date_start`` is after the audit period
        """
        if date_start and worksheet.date_end and date_start > worksheet.date_end:
            raise UserError(
                _(
                    """
Context: Upload a Permanent File document
Database ID: %s
Problem: Valid From is after the end of the audit period (%s), so the file \
would not appear on this line
Solution: Choose a Valid From on or before that day
"""
                )
                % (worksheet.id, format_date(self.env, worksheet.date_end))
            )

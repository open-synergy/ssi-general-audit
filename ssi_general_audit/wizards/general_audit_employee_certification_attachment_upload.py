# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo import _, fields, models
from odoo.exceptions import UserError


class GeneralAuditEmployeeCertificationAttachmentUpload(models.TransientModel):
    """Upload files to an audit certification of an employee.

    Opened from the upload button in the list of audit certifications on the
    employee form.  The files are added to the ones the certification already
    holds.
    """

    _name = "general_audit_employee_certification_attachment_upload"
    _description = "General Audit Employee Certification - Upload Attachment"

    attachment_ids = fields.Many2many(
        string="Files",
        comodel_name="ir.attachment",
        relation="rel_ga_employee_certification_upload_2_attachment",
        column1="wizard_id",
        column2="attachment_id",
        help="Files to attach to the certification.",
    )

    def _get_certification(self):
        """Return the certification the wizard was opened from.

        :return: the audit certification
        :rtype: recordset
        :raises UserError: if the wizard was not opened from a saved
            certification
        """
        self.ensure_one()
        model = "general_audit_employee_certification"
        certification = self.env[model]
        if self.env.context.get("active_model") == model:
            certification = certification.browse(
                self.env.context.get("active_id")
            ).exists()
        if not certification:
            error_message = (
                _(
                    """
                Context: Upload a certification file
                Database ID: %s
                Problem: The window was not opened from a saved certification
                Solution: Save the employee, then use the upload button again
                """
                )
                % (self.id)
            )
            raise UserError(error_message)
        return certification

    def action_submit(self):
        """Add the uploaded files to the certification.

        :return: action closing the wizard
        :rtype: dict
        """
        self.ensure_one()
        certification = self._get_certification()
        if self.attachment_ids:
            self._release_own_attachments()
            certification.write(
                {"attachment_ids": [(4, item.id) for item in self.attachment_ids]}
            )
        return {"type": "ir.actions.act_window_close"}

    def _release_own_attachments(self):
        """Detach the files that Odoo linked to this upload window.

        Files chosen after a refused Submit are linked to the saved wizard.
        Without a record again, they are linked to the certification like any
        new upload.  Files of other records or other users are left untouched.
        """
        self.ensure_one()
        own = self.attachment_ids.sudo().filtered(
            lambda attachment: attachment.res_model == self._name
            and attachment.res_id == self.id
            and not attachment.res_field
            and attachment.create_uid == self.env.user
        )
        own.write({"res_id": 0})

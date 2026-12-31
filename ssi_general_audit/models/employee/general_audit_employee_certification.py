# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class GeneralAuditEmployeeCertification(models.Model):
    """
    Audit certification held by an employee.

    Each record is one certificate together with its files, so audit
    worksheets can refer to it instead of asking for the files again.
    """

    _name = "general_audit_employee_certification"
    _description = "General Audit Employee Certification"
    _order = "date_start desc, id desc"

    employee_id = fields.Many2one(
        string="Employee",
        comodel_name="hr.employee",
        required=True,
        ondelete="cascade",
        help="Employee who holds this certification.",
    )
    name = fields.Char(
        string="Certification",
        required=True,
        help="Name of the certification.",
    )
    certification_number = fields.Char(
        string="Certification Number",
        help="Number printed on the certificate.",
    )
    issuer_id = fields.Many2one(
        string="Issued By",
        comodel_name="res.partner",
        domain=[("is_company", "=", True)],
        help="Organization that issued this certification.",
    )
    location = fields.Char(
        string="Location",
        help="City or place where the certification was obtained.",
    )
    date_start = fields.Date(
        string="Date Start",
        help="First day the certification is valid.",
    )
    date_end = fields.Date(
        string="Date End",
        help="Last day the certification is valid.",
    )
    expire = fields.Boolean(
        string="Expire",
        default=True,
        help="If checked, this certification has an expiry date.",
    )
    active = fields.Boolean(
        string="Active",
        default=True,
        help="Uncheck to hide this certification without deleting it.",
    )
    note = fields.Text(
        string="Note",
        help="Additional information about this certification.",
    )
    attachment_ids = fields.Many2many(
        string="Attachments",
        comodel_name="ir.attachment",
        relation="rel_general_audit_employee_certification_attachment",
        column1="certification_id",
        column2="attachment_id",
        help="Scans or files of the certificate.",
    )
    # The employee tree shows attachment_ids as tags, which only loads the
    # file names. The popup form needs its own field to load the file type
    # too, otherwise the file widget crashes.
    form_attachment_ids = fields.Many2many(
        string="Certificate Files",
        comodel_name="ir.attachment",
        related="attachment_ids",
        readonly=False,
        help="Open or remove the files of the certificate.",
    )

    @api.constrains("date_start", "date_end")
    def _constrains_date_end(self):
        """Reject a certification that ends before it starts.

        :raises ValidationError: if ``date_end`` is earlier than
            ``date_start``
        """
        for record in self:
            if (
                record.date_start
                and record.date_end
                and record.date_end < record.date_start
            ):
                error_message = (
                    _(
                        """
                Context: Record audit certification
                Database ID: %s
                Problem: Date End is earlier than Date Start
                Solution: Set Date End on or after Date Start
                """
                    )
                    % (record.id)
                )
                raise ValidationError(error_message)

    @api.model_create_multi
    def create(self, vals_list):
        """Create certifications and link their new files to them.

        :param vals_list: list of values of the records to create
        :return: the created records
        """
        records = super().create(vals_list)
        records._bind_attachments()
        return records

    def write(self, vals):
        """Write certifications and link their new files to them.

        :param vals: values to write
        :return: ``True``
        """
        result = super().write(vals)
        if "attachment_ids" in vals:
            self._bind_attachments()
        return result

    def _bind_attachments(self):
        """Attach the files that do not belong to any record yet.

        Files uploaded on an unsaved line have no ``res_id``, which makes
        them readable by their uploader only. Linking them to the
        certification lets everyone who can read it open them.
        """
        for record in self:
            attachments = record.attachment_ids.filtered(lambda a: not a.res_id)
            attachments.write({"res_model": record._name, "res_id": record.id})

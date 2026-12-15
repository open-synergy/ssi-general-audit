# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class GeneralAuditEmployeeExperience(models.Model):
    """
    General audit work experience of an employee.

    Each record is one period during which the employee worked on general
    audit, either for this firm or for a previous employer. The periods are
    summarized into the total years of audit experience of the employee.
    """

    _name = "general_audit_employee_experience"
    _description = "General Audit Employee Experience"
    _order = "date_start desc, id desc"

    employee_id = fields.Many2one(
        string="Employee",
        comodel_name="hr.employee",
        required=True,
        ondelete="cascade",
        help="Employee who owns this audit experience period.",
    )
    employer_id = fields.Many2one(
        string="Employer",
        comodel_name="res.partner",
        domain=[("is_company", "=", True)],
        help="Company where the employee gained this audit experience.",
    )
    job_level = fields.Char(
        string="Job Level",
        help="Job level held by the employee during this period.",
    )
    location = fields.Char(
        string="Location",
        help="City or place where the work was performed.",
    )
    date_start = fields.Date(
        string="Date Start",
        required=True,
        help="First day of the experience period.",
    )
    date_end = fields.Date(
        string="Date End",
        help="Last day of the experience period. Leave empty while the "
        "period is still running.",
    )
    note = fields.Text(
        string="Note",
        help="Additional information about this experience period.",
    )

    @api.constrains("date_start", "date_end")
    def _constrains_date_end(self):
        """Reject a period that ends before it starts.

        :raises ValidationError: if ``date_end`` is earlier than
            ``date_start``
        """
        for record in self:
            if record.date_end and record.date_end < record.date_start:
                error_message = """
                Context: Record general audit experience
                Database ID: %s
                Problem: Date End is earlier than Date Start
                Solution: Set Date End on or after Date Start, or leave it empty
                """ % (
                    record.id
                )
                raise ValidationError(_(error_message))

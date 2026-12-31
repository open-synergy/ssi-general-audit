# Copyright 2025 OpenSynergy Indonesia
# Copyright 2025 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class GeneralAuditWSb9d8a5cPersonnel(models.Model):
    """Detail line: Candidate personnel for the audit engagement team.

    Records each employee being considered for inclusion in the engagement
    team within the ``general_audit_ws_b9d8a5c`` worksheet. Each line
    captures the candidate's job role, years of experience, whether they
    are formally proposed as a team member, and the audit certifications of
    the employee that support the competency verification.

    Only employees with ``audit_ok = True`` can be selected. This dataset
    forms the basis for the competency, availability, and independency
    analysis sub-records generated via ``action_create_summary``.

    Model: ``general_audit_ws_b9d8a5c.personnel``
    Parent worksheet: ``general_audit_ws_b9d8a5c``
    SA Reference: SA 220
    """

    _name = "general_audit_ws_b9d8a5c.personnel"
    _description = (
        "Competency, Availability and Independency "
        "Of Assignment Team (b9d8a5c) - Personnel"
    )
    _order = "sequence, id"
    _sql_constraints = [
        (
            "unique_worksheet_employee",
            "unique(worksheet_id, employee_id)",
            "Employee must be unique per worksheet.",
        ),
    ]

    worksheet_id = fields.Many2one(
        string="# Worksheet",
        comodel_name="general_audit_ws_b9d8a5c",
        required=True,
        ondelete="cascade",
    )
    sequence = fields.Integer(
        string="Sequence",
        required=True,
        default=10,
    )
    employee_id = fields.Many2one(
        string="Employee",
        comodel_name="hr.employee",
        required=True,
        domain="[('audit_ok', '=', True)]",
        ondelete="restrict",
    )
    job_id = fields.Many2one(
        string="Job",
        comodel_name="hr.job",
        required=True,
        ondelete="restrict",
    )
    year_experience = fields.Integer(
        string="Experience (years)",
        readonly=True,
        states={
            "open": [
                ("readonly", False),
            ],
        },
    )
    proposed = fields.Selection(
        string="Proposed As Team",
        selection=[
            ("yes", "Yes"),
            ("no", "No"),
        ],
        default="no",
    )
    audit_certification_ids = fields.Many2many(
        string="Audit Certifications",
        comodel_name="general_audit_employee_certification",
        relation="rel_ga_b9d8a5c_personnel_2_certification",
        column1="b9d8a5c_personnel_id",
        column2="certification_id",
        domain="[('employee_id', '=', employee_id)]",
        help="Certifications of the employee that support the competency.",
    )

    state = fields.Selection(
        related="worksheet_id.state",
        compute_sudo=True,
    )

    @api.onchange(
        "employee_id",
    )
    def onchange_job_id(self):
        self.job_id = False
        if self.employee_id:
            self.job_id = self.employee_id.job_id

    @api.onchange(
        "employee_id",
    )
    def onchange_year_experience(self):
        """Fill the years of experience from the selected employee.

        ``sudo()`` is needed because auditors without HR access cannot read
        the experience of an employee. The result is 0 when the employee has
        no experience data, so it can be typed manually.
        """
        self.year_experience = self.employee_id.sudo().audit_experience_year

    @api.onchange(
        "employee_id",
    )
    def onchange_audit_certification_ids(self):
        """Empty the certifications when the employee changes."""
        self.audit_certification_ids = False

    @api.constrains(
        "employee_id",
        "audit_certification_ids",
    )
    def _constrains_audit_certification_ids(self):
        """Reject a certification that belongs to another employee.

        :raises ValidationError: if a selected certification is not held by
            the employee of the line
        """
        for record in self.sudo():
            certifications = record.audit_certification_ids
            if any(c.employee_id != record.employee_id for c in certifications):
                error_message = _(
                    """
                Context: Select audit certification
                Database ID: %s
                Problem: Certification belongs to another employee
                Solution: Select certifications of the employee on this line
                """
                )
                raise ValidationError(error_message % record.id)

    def action_select_audit_certification(self):
        """Open this line in a dialog of its audit certifications.

        The certifications can only be ticked while the worksheet is open;
        their files can be downloaded in any status.

        :return: window action of this line, shown in a dialog
        """
        self.ensure_one()
        name = _("Audit Certifications")
        if self.state == "open":
            name = _("Select Certifications")
        view = self.env.ref(
            "ssi_general_audit_worksheet_acceptance_continuance."
            "general_audit_ws_b9d8a5c_personnel_view_form_certification"
        )
        return {
            "name": name,
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "views": [(view.id, "form")],
            "target": "new",
        }

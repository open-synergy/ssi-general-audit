# Copyright 2025 OpenSynergy Indonesia
# Copyright 2025 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models


class HrEmployee(models.Model):
    """
    Extension Model Karyawan untuk Kebutuhan Audit.

    Menambahkan flag ``audit_ok`` ke model ``hr.employee`` standar Odoo
    untuk menandai karyawan yang memiliki kualifikasi/wewenang untuk
    melakukan pekerjaan audit. Flag ini digunakan sebagai filter saat
    memilih anggota tim audit dalam engagement general audit.
    """

    _inherit = "hr.employee"

    audit_ok = fields.Boolean(
        string="Can Audit",
        default=False,
        help="If checked, this employee can audit.",
    )
    audit_experience_ids = fields.One2many(
        string="General Audit Experiences",
        comodel_name="general_audit_employee_experience",
        inverse_name="employee_id",
        help="Periods of general audit work experience of this employee.",
    )
    audit_certification_ids = fields.One2many(
        string="Audit Certifications",
        comodel_name="general_audit_employee_certification",
        inverse_name="employee_id",
        help="Audit certifications held by this employee.",
    )
    audit_experience_year = fields.Integer(
        string="Experience (years)",
        compute="_compute_audit_experience_year",
        compute_sudo=True,
        help="Years of general audit experience as of today, rounded up. "
        "Overlapping periods are counted once and gaps are not counted.",
    )

    @api.depends(
        "audit_experience_ids.date_start",
        "audit_experience_ids.date_end",
    )
    def _compute_audit_experience_year(self):
        """Compute the years of general audit experience as of today.

        Periods starting in the future are ignored, and an empty or future
        ``date_end`` counts until today. ``date_end`` is inclusive, so
        overlapping or adjacent periods are merged before being measured.
        The years, months, and days of the merged periods are summed (31
        days make a month) and rounded up to full years, so 2 years 11
        months count as 3 and any experience under one year counts as 1.
        """
        today = fields.Date.context_today(self)
        one_day = relativedelta(days=1)
        for record in self:
            periods = sorted(
                (line.date_start, min(line.date_end or today, today))
                for line in record.audit_experience_ids
                if line.date_start and line.date_start <= today
            )
            merged = []
            for start, end in periods:
                if merged and start <= merged[-1][1] + one_day:
                    merged[-1][1] = max(merged[-1][1], end)
                else:
                    merged.append([start, end])
            years = months = days = 0
            for start, end in merged:
                duration = relativedelta(end + one_day, start)
                years += duration.years
                months += duration.months
                days += duration.days
            months += days // 31
            result = years + months // 12
            if months % 12 or days % 31:
                result += 1
            record.audit_experience_year = result

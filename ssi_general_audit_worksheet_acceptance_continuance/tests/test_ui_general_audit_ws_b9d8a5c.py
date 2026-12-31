# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

# HttpSavepointCase -- NOT HttpCase. 14.0's plain HttpCase has no cls.env
# in setUpClass, and the Pre-Condition fixture below needs it there.
from odoo.tests import HttpSavepointCase, tagged

from .ui_fixture import create_open_general_audit


@tagged("post_install", "-at_install")
class TestUiGeneralAuditWsB9d8a5c(HttpSavepointCase):
    """Tour tests for the ``general_audit_ws_b9d8a5c`` work instructions."""

    @classmethod
    def setUpClass(cls):
        """Create the fixtures of the tours.

        The Create tour selects the audit by its fixed number
        ``TOUR-B9D8A5C-GA`` and creates its own worksheet against it, so that
        audit must not have a ``general_audit_ws_b9d8a5c`` worksheet yet. The
        Select Audit Certification tour uses a second audit with an open
        worksheet, one personnel line and one certification of the employee that
        has a file.
        """
        super().setUpClass()
        cls.audit = create_open_general_audit(cls.env, "TOUR-B9D8A5C-GA")

        # Fixture of the Select Audit Certification tour: an open worksheet
        # with one personnel line whose employee holds a certification.
        admin = cls.env.ref("base.user_admin")
        audit = create_open_general_audit(cls.env, "TOUR-B9D8A5C-CERT-GA")
        ws_type = cls.env.ref(
            "ssi_general_audit_worksheet_acceptance_continuance."
            "worksheet_type_b9d8a5c"
        )
        worksheet = (
            cls.env["general_audit_ws_b9d8a5c"]
            .with_user(admin)
            .create({"general_audit_id": audit.id, "type_id": ws_type.id})
        )
        worksheet.with_user(admin).action_open()
        worksheet.sudo().write({"name": "TOUR-B9D8A5C-CERT"})
        job = cls.env["hr.job"].create({"name": "Tour Audit Senior"})
        employee = cls.env["hr.employee"].create(
            {
                "name": "Tour Certified Auditor",
                "job_id": job.id,
                "audit_ok": True,
            }
        )
        cls.env["general_audit_employee_certification"].create(
            {
                "employee_id": employee.id,
                "name": "Tour Audit Certificate",
                "attachment_ids": [
                    (0, 0, {"name": "certificate.txt", "datas": b"dG91cg=="})
                ],
            }
        )
        other_employee = cls.env["hr.employee"].create(
            {"name": "Tour Other Auditor", "audit_ok": True}
        )
        cls.env["general_audit_employee_certification"].create(
            {"employee_id": other_employee.id, "name": "Tour Foreign Certificate"}
        )
        cls.env["general_audit_ws_b9d8a5c.personnel"].create(
            {
                "worksheet_id": worksheet.id,
                "employee_id": employee.id,
                "job_id": job.id,
            }
        )

    def test_create(self):
        """Run the Create tour.

        IK: docs/general_audit_ws_b9d8a5c/01-create.md
        """
        self.start_tour(
            "/web",
            "ssi_general_audit_worksheet_acceptance_continuance_b9d8a5c_create",
            login="admin",
        )

    def test_select_audit_certification(self):
        """Run the Select Audit Certification tour.

        IK: docs/general_audit_ws_b9d8a5c/04-select-audit-certification.md
        """
        self.start_tour(
            "/web",
            "ssi_general_audit_worksheet_acceptance_continuance_"
            "b9d8a5c_select_audit_certification",
            login="admin",
        )

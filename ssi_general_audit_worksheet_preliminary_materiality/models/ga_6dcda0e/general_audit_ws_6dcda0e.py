# Copyright 2022 OpenSynergy Indonesia
# Copyright 2022 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from odoo.addons.ssi_decorator import ssi_decorator


class GeneralAuditWS6dcda0e(models.Model):
    """
    WS: Specific Materiality (6dcda0e) — ISA 320 / SA 320.

    Maps each standard detail (account type) in the General Audit against
    the materiality thresholds computed in the Materiality Computation
    worksheet (``general_audit_ws_d9d2b44``) to determine whether individual
    account balances are **Material (M)** or **Immaterial (IM)**.

    The classification logic per mapping line:

    * If |account balance| ≥ base materiality threshold → **Material**.
    * Otherwise → **Immaterial**.
    * The auditor can override by ticking ``use_specific_materiality`` and
      entering a custom ``specific_materiality`` amount for an account.
      When overridden, the final classification is always *Material*.

    ``materiality_type`` controls whether Overall Materiality or Performance
    Materiality is used as the comparison threshold.  ``base_amount_source``
    is inherited from the linked computation worksheet and determines which
    account balance (Extrapolation or End Period) is compared.

    The specific materiality mapping results feed the Planning Memorandum
    (``general_audit_ws_fbbe0f8``) for summary reporting.
    """

    _name = "general_audit_ws_6dcda0e"
    _description = "Specific Materiality (6dcda0e)"
    _inherit = [
        "general_audit_worksheet_mixin",
    ]
    _type_xml_id = (
        "ssi_general_audit_worksheet_preliminary_materiality.worksheet_type_6dcda0e"
    )

    worksheet_d9d2b44_id = fields.Many2one(
        string="# WS D9D2B44",
        comodel_name="general_audit_ws_d9d2b44",
        required=False,
        readonly=True,
        ondelete="restrict",
        states={
            "open": [
                ("readonly", False),
                ("required", True),
            ],
        },
        help=(
            "Link to the Materiality Computation (d9d2b44) worksheet that "
            "provides overall and performance materiality thresholds."
        ),
    )

    @api.depends(
        "worksheet_d9d2b44_id.base_amount_source",
        "state",
    )
    def _compute_base_amount_source(self):
        """Follow the balance type of the Materiality Computation.

        A worksheet that waits for approval or is done keeps its stored
        value. An empty stored value, as in a column that was just added,
        is still filled from the source.
        """
        for record in self:
            result = False
            if record.state in ["confirm", "done"]:
                result = record.base_amount_source
            if not result:
                result = record.worksheet_d9d2b44_id.base_amount_source
            record.base_amount_source = result

    base_amount_source = fields.Selection(
        string="Balance Type",
        selection=[
            ("extrapolation", "Extrapolation"),
            ("end_period", "End Period"),
        ],
        compute="_compute_base_amount_source",
        compute_sudo=True,
        store=True,
        help=(
            "Balance source used when deriving the base amount: "
            "Extrapolation or End Period."
        ),
    )

    @api.depends(
        "worksheet_d9d2b44_id",
        "materiality_type",
        "worksheet_d9d2b44_id.overall_materiality",
        "worksheet_d9d2b44_id.performance_materiality",
        "state",
    )
    def _compute_base_amount(self):
        """Take the threshold from the Materiality Computation.

        A worksheet that waits for approval or is done keeps its stored
        threshold.
        """
        for record in self:
            if record.state in ["confirm", "done"]:
                record.base = record.base
                continue

            base = 0.0
            if record.worksheet_d9d2b44_id:
                worksheet_d9d2b44 = record.worksheet_d9d2b44_id

                if record.materiality_type == "om":
                    base = worksheet_d9d2b44.overall_materiality
                else:
                    base = worksheet_d9d2b44.performance_materiality

            record.base = base

    base = fields.Monetary(
        string="Balance",
        compute="_compute_base_amount",
        compute_sudo=True,
        store=True,
        currency_field="currency_id",
        help=(
            "Base threshold amount (Overall or Performance Materiality) "
            "derived from the linked computation worksheet."
        ),
    )

    materiality_type = fields.Selection(
        string="Materiality Type",
        selection=[
            ("om", "Overall Materiality"),
            ("pm", "Performance Materiality"),
        ],
        required=False,
        default="pm",
        readonly=True,
        states={
            "open": [
                ("readonly", False),
                ("required", True),
            ],
        },
        help=(
            "Choose which materiality threshold to use in this worksheet: "
            "Overall or Performance."
        ),
    )
    materiality_mapping_ids = fields.One2many(
        string="Materiality Mapping",
        comodel_name="general_audit_ws_6dcda0e_materiality_mapping",
        inverse_name="worksheet_id",
        readonly=True,
        states={
            "open": [
                ("readonly", False),
            ],
        },
        help="Mapping lines of standard details with their materiality assessment.",
    )

    def _check_worksheet_unlocked(self):
        """Refuse to rebuild figures of a locked worksheet.

        The buttons are hidden outside On Progress, but the methods are
        still reachable through RPC or from a form that was not refreshed.

        :raises UserError: when a worksheet is waiting for approval or done
        """
        for record in self.sudo():
            if record.state in ("confirm", "done"):
                error_message = """
Context: Reload specific materiality
Database ID: %s
Problem: Worksheet %s is waiting for approval or done
Solution: Cancel or restart the worksheet first
""" % (
                    record.id,
                    record.name,
                )
                raise UserError(_(error_message))

    def action_reload_materiality_mapping(self):
        self._check_worksheet_unlocked()
        for record in self.sudo():
            record._populate()

    def _populate(self):
        self.ensure_one()
        Detail = self.env["general_audit_ws_6dcda0e_materiality_mapping"]

        worksheets = self.general_audit_id.standard_detail_ids
        mapping = {
            chk.standard_detail_id.id: chk for chk in self.materiality_mapping_ids
        }

        for ws in worksheets:
            if ws.id not in mapping:
                Detail.create(
                    {
                        "worksheet_id": self.id,
                        "standard_detail_id": ws.id,
                    }
                )

        worksheet_ids = set(worksheets.ids)
        for chk in self.materiality_mapping_ids:
            if chk.standard_detail_id.id not in worksheet_ids:
                chk.unlink()

    @ssi_decorator.pre_confirm_check()
    def _10_check_balance_type(self):
        self.ensure_one()
        criteria = [
            ("general_audit_id", "=", self.general_audit_id.id),
            ("type_id", "=", self.type_id.id),
            ("base_amount_source", "=", self.base_amount_source),
            ("id", "!=", self.id),
        ]
        check = self.search(criteria)
        if check:
            error_message = """
            Context: Confirmation for %s
            Database ID: %s
            Problem: Balance type %s is already used for General Audit %s.
            """ % (
                self.type_id.name,
                self.id,
                self.base_amount_source,
                self.name,
            )
            raise ValidationError(_(error_message))

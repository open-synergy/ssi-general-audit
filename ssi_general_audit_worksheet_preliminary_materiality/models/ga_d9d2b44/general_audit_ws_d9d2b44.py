# Copyright 2022 OpenSynergy Indonesia
# Copyright 2022 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from odoo.addons.ssi_decorator import ssi_decorator


class GeneralAuditWSd9d2b44(models.Model):
    """
    WS: Materiality Computation (d9d2b44) — ISA 320 / SA 320.

    Calculates the three materiality thresholds required by ISA 320:

    * **Overall Materiality (OM)** =
      ``overall_materiality_percentage`` / 100 × ``base_computation_amount``
    * **Performance Materiality (PM)** =
      ``performance_materiality_percentage`` / 100 × OM
    * **Tolerable Misstatement (TM)** =
      ``tolerable_misstatement_percentage`` / 100 × PM

    The **base amount** is derived from a ``trial_balance_computation_item``
    record (e.g., total revenue, total assets, normalised profit before tax)
    and can be sourced from either *Extrapolation* or *End Period* figures
    via ``base_amount_source``.  Alternatively the auditor can tick
    ``other_amount_ok`` and enter a manual ``other_base_amount``.

    The computed OM, PM, and TM figures flow into the Specific Materiality
    worksheet (``general_audit_ws_6dcda0e``) and the Planning Memorandum
    detail (``general_audit_ws_fbbe0f8``).
    """

    _name = "general_audit_ws_d9d2b44"
    _description = "Materiality Computation (d9d2b44)"
    _inherit = [
        "general_audit_worksheet_mixin",
    ]
    _type_xml_id = (
        "ssi_general_audit_worksheet_preliminary_materiality.worksheet_type_d9d2b44"
    )

    entity_condition_id = fields.Many2one(
        string="Entity Condition",
        comodel_name="general_audit_entity_condition",
        readonly=True,
        states={
            "open": [
                ("readonly", False),
            ],
        },
        help=(
            "Entity condition that best represents the client's business "
            "(e.g. profit before tax, EBITDA, assets/liabilities, net "
            "assets), used to justify the benchmark selected for "
            "materiality computation."
        ),
    )
    worksheet_6dcda0e_ids = fields.One2many(
        string="Specific Materiality Worksheets",
        comodel_name="general_audit_ws_6dcda0e",
        inverse_name="worksheet_d9d2b44_id",
        help=(
            "Specific Materiality (6dcda0e) worksheets that reference "
            "this Materiality Computation as their base."
        ),
    )

    @api.depends(
        "worksheet_6dcda0e_ids",
    )
    def _compute_worksheet_6dcda0e_id(self):
        """Auto-link the Specific Materiality worksheet, if any exists.

        :return: nothing; assigns ``worksheet_6dcda0e_id``
        """
        for document in self:
            result = False
            if document.worksheet_6dcda0e_ids:
                result = document.worksheet_6dcda0e_ids[0]
            document.worksheet_6dcda0e_id = result

    worksheet_6dcda0e_id = fields.Many2one(
        string="# Specific Materiality Worksheet",
        comodel_name="general_audit_ws_6dcda0e",
        compute="_compute_worksheet_6dcda0e_id",
        store=True,
        compute_sudo=True,
        help=(
            "Cross-reference to the Specific Materiality (6dcda0e) "
            "worksheet that maps individual account balances against "
            "the thresholds computed here. Automatically linked from the "
            "Specific Materiality worksheet that points back to this "
            "Materiality Computation."
        ),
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
Context: Reload materiality computation
Database ID: %s
Problem: Worksheet %s is waiting for approval or done
Solution: Cancel or restart the worksheet first
""" % (
                    record.id,
                    record.name,
                )
                raise UserError(_(error_message))

    def action_reload_worksheet_6dcda0e_id(self):
        """Force a refresh of the linked Specific Materiality worksheet.

        Recomputes ``worksheet_6dcda0e_id`` from the Specific Materiality
        worksheets that currently point back to this Materiality
        Computation, without waiting for a dependency-triggered
        recomputation. Useful when the link was created before this
        field existed on the record.
        """
        self._check_worksheet_unlocked()
        for record in self.sudo():
            record._compute_worksheet_6dcda0e_id()

    @api.depends(
        "base_computation_amount",
        "other_base_amount",
        "performance_materiality_percentage",
        "overall_materiality_percentage",
        "tolerable_misstatement_percentage",
        "state",
    )
    def _compute_materiality(self):
        """Derive the three materiality amounts from the base amount.

        A worksheet that waits for approval or is done keeps its stored
        amounts.
        """
        for document in self:
            if document.state in ["confirm", "done"]:
                document.overall_materiality = document.overall_materiality
                document.performance_materiality = document.performance_materiality
                document.tolerable_misstatement = document.tolerable_misstatement
                continue

            document.overall_materiality = (
                document.overall_materiality_percentage / 100.00
            ) * document.base_computation_amount
            document.performance_materiality = (
                document.performance_materiality_percentage / 100.00
            ) * document.overall_materiality
            document.tolerable_misstatement = (
                document.tolerable_misstatement_percentage / 100.00
            ) * document.performance_materiality

    @api.depends(
        "general_audit_id",
        "computation_item_id",
        "other_amount_ok",
        "other_base_amount",
        "base_amount_source",
        "general_audit_id.computation_ids",
        "general_audit_id.computation_ids.computation_item_id",
        "general_audit_id.computation_ids.extrapolation_amount",
        "general_audit_id.computation_ids.home_amount",
        "state",
    )
    def _compute_base(self):
        """Take the base amount from the General Audit computation.

        A worksheet that waits for approval or is done keeps its stored
        values.
        """
        Computation = self.env["general_audit.computation"]
        for document in self:
            if document.state in ["confirm", "done"]:
                document.general_audit_computation_id = (
                    document.general_audit_computation_id
                )
                document.base_computation_amount = document.base_computation_amount
                continue

            general_audit_computation_id = False
            base_computation_amount = 0.0
            if (
                document.general_audit_id
                and document.computation_item_id
                and document.base_amount_source
            ):
                criteria = [
                    ("general_audit_id.id", "=", document.general_audit_id.id),
                    ("computation_item_id.id", "=", document.computation_item_id.id),
                ]
                computations = Computation.search(criteria)
                if len(computations) > 0:
                    general_audit_computation_id = computations[0]
                    if document.base_amount_source == "extrapolation":
                        base_computation_amount = (
                            general_audit_computation_id.extrapolation_amount
                        )
                    elif document.base_amount_source == "end_period":
                        base_computation_amount = (
                            general_audit_computation_id.home_amount
                        )

            if document.other_amount_ok:
                base_computation_amount = document.other_base_amount

            document.general_audit_computation_id = general_audit_computation_id
            document.base_computation_amount = base_computation_amount

    base_amount_source = fields.Selection(
        string="Balance Type",
        selection=[
            ("extrapolation", "Extrapolation"),
            ("end_period", "End Period"),
        ],
        required=False,
        default="extrapolation",
        readonly=True,
        states={
            "open": [
                ("readonly", False),
                ("required", True),
            ],
        },
        help=(
            "Source of the base amount used in materiality computation: "
            "Extrapolation or End Period."
        ),
    )

    @api.depends(
        "general_audit_id",
    )
    def _compute_allowed_computation_item_ids(self):
        for record in self:
            record.allowed_computation_item_ids = [(5, 0, 0)]
            if record.general_audit_id:
                record.allowed_computation_item_ids = [
                    (
                        6,
                        0,
                        record.general_audit_id.computation_ids.mapped(
                            "computation_item_id"
                        ).ids,
                    )
                ]

    allowed_computation_item_ids = fields.Many2many(
        string="Allowed Computation Item To Use",
        comodel_name="trial_balance_computation_item",
        compute="_compute_allowed_computation_item_ids",
        store=False,
        help=("Computation items available based on the selected General " "Audit."),
    )

    computation_item_id = fields.Many2one(
        string="Computation Item To Use",
        comodel_name="trial_balance_computation_item",
        readonly=True,
        states={
            "open": [
                ("readonly", False),
            ],
        },
        ondelete="restrict",
        help=(
            "Computation item from the General Audit whose value will be "
            "used to derive the base amount."
        ),
    )
    general_audit_computation_id = fields.Many2one(
        string="General Audit Computation",
        comodel_name="general_audit.computation",
        compute="_compute_base",
        store=True,
        help=(
            "Matched General Audit computation record for the selected "
            "computation item."
        ),
    )
    base_computation_amount = fields.Monetary(
        string="Base Amount for Materiality Computation",
        compute="_compute_base",
        compute_sudo=True,
        store=True,
        currency_field="currency_id",
        help="Calculated base amount used to compute materiality.",
    )
    other_amount_ok = fields.Boolean(
        string="Use Other Amount",
        default=False,
        readonly=True,
        states={
            "open": [
                ("readonly", False),
            ],
        },
        help=(
            "Enable to override the computed base with a custom 'Other " "Base Amount'."
        ),
    )
    other_amount_source = fields.Char(
        string="Other Amount's Source",
        readonly=True,
        states={
            "open": [
                ("readonly", False),
            ],
        },
        help="Describe the source/rationale of the custom 'Other Base Amount'.",
    )
    other_base_amount = fields.Monetary(
        string="Other Base Amount",
        default=0.0,
        required=True,
        readonly=True,
        currency_field="currency_id",
        states={
            "open": [
                ("readonly", False),
            ],
        },
        help="Custom base amount to use when 'Use Other Amount' is enabled.",
    )
    overall_materiality_percentage = fields.Float(
        string="Overall Materiality Percentage",
        default=0.0,
        required=False,
        readonly=True,
        states={
            "open": [
                ("readonly", False),
                ("required", True),
            ],
        },
        help=(
            "Percentage applied to the base amount to compute Overall " "Materiality."
        ),
    )
    overall_materiality = fields.Monetary(
        string="Overall Materiality",
        compute="_compute_materiality",
        compute_sudo=True,
        store=True,
        currency_field="currency_id",
        help="Computed Overall Materiality amount.",
    )
    overall_materiality_consideration = fields.Text(
        string="Overall Materiality Consideration",
        readonly=True,
        states={
            "open": [
                ("readonly", False),
            ],
        },
        help=(
            "Considerations and professional judgement supporting the "
            "selected overall materiality percentage."
        ),
    )
    performance_materiality_percentage = fields.Float(
        string="Performance Materiality Percentage",
        default=0.0,
        required=False,
        readonly=True,
        states={
            "open": [
                ("readonly", False),
                ("required", True),
            ],
        },
        help=(
            "Percentage of Overall Materiality used to compute Performance "
            "Materiality."
        ),
    )
    performance_materiality = fields.Monetary(
        string="Performance Materiality",
        compute="_compute_materiality",
        compute_sudo=True,
        store=True,
        currency_field="currency_id",
        help="Computed Performance Materiality amount.",
    )
    performance_materiality_consideration = fields.Text(
        string="Performence Materiality Consideration",
        readonly=True,
        states={
            "open": [
                ("readonly", False),
            ],
        },
        help=(
            "Considerations and professional judgement supporting the "
            "selected performance materiality percentage."
        ),
    )
    tolerable_misstatement_percentage = fields.Float(
        string="Tolerable Misstatement Percentage",
        default=0.0,
        required=False,
        readonly=True,
        states={
            "open": [
                ("readonly", False),
                ("required", True),
            ],
        },
        help=(
            "Percentage of Performance Materiality used to compute the "
            "Tolerable Misstatement."
        ),
    )
    tolerable_misstatement = fields.Monetary(
        string="Tolerable Misstatement",
        compute="_compute_materiality",
        compute_sudo=True,
        store=True,
        currency_field="currency_id",
        help="Computed Tolerable Misstatement amount.",
    )
    tolerable_misstatement_consideration = fields.Text(
        string="Tolerable Misstatement Consideration",
        readonly=True,
        states={
            "open": [
                ("readonly", False),
            ],
        },
        help=(
            "Considerations and professional judgement supporting the "
            "selected tolerable misstatement percentage."
        ),
    )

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

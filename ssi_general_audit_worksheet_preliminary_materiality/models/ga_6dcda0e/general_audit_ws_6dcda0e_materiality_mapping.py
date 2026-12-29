# Copyright 2021 PT Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class GeneralAuditWS6dcda0e1MaterialityMapping(models.Model):
    """
    Materiality mapping line for the Specific Materiality worksheet (6dcda0e).

    One record per standard detail (account/section).  The line determines
    whether the account balance meets the materiality threshold and stores:

    * ``balance`` — account balance sourced from End Period or Extrapolation
      figures (determined by the linked computation worksheet's
      ``base_amount_source``).
    * ``materiality`` — raw materiality classification: *M* (material) or
      *IM* (immaterial) based on balance vs. threshold comparison.
    * ``use_specific_materiality`` / ``specific_materiality`` — override
      fields; when ticked, ``final_materiality`` is forced to *M*.
    * ``final_materiality`` — the definitive classification used for audit
      scope decisions.

    Material accounts identified here drive the scope of substantive testing
    and are referenced in the audit work program.
    """

    _name = "general_audit_ws_6dcda0e_materiality_mapping"
    _description = "General Audit WS 6DCDA0E1 - Materiality Mapping"
    _order = "sequence, worksheet_id, id"

    @api.depends(
        "balance",
        "worksheet_id.materiality_type",
        "use_specific_materiality",
        "specific_materiality",
        "worksheet_id.worksheet_d9d2b44_id.overall_materiality",
        "worksheet_id.worksheet_d9d2b44_id.performance_materiality",
        "worksheet_id.worksheet_d9d2b44_id.base_amount_source",
        "worksheet_id.state",
        "standard_detail_id",
        "standard_detail_id.home_statement_balance",
        "standard_detail_id.adjusted_extrapolation_balance",
    )
    def _compute_materiality(self):
        """Derive ``balance``/``materiality``/``final_materiality``.

        Reads ``standard_detail_id.home_statement_balance`` (End Period
        source) or ``standard_detail_id.adjusted_extrapolation_balance``
        (Extrapolation source) as the account balance, compares its
        absolute value against the overall/performance materiality
        threshold of the linked computation worksheet, and forces
        *Material* when ``use_specific_materiality`` is ticked.

        Lines of a worksheet that waits for approval or is done keep
        their stored values.
        """
        for document in self:
            if document.worksheet_id.state in ["confirm", "done"]:
                document.balance = document.balance
                document.materiality = document.materiality
                document.final_materiality = document.final_materiality
                continue

            materiality = "im"
            base = balance = 0.0
            worksheet = document.worksheet_id

            if worksheet.worksheet_d9d2b44_id:
                worksheet_d9d2b44 = worksheet.worksheet_d9d2b44_id
                if worksheet_d9d2b44.base_amount_source == "extrapolation":
                    balance = document.standard_detail_id.adjusted_extrapolation_balance
                elif worksheet_d9d2b44.base_amount_source == "end_period":
                    balance = document.standard_detail_id.home_statement_balance

                if worksheet.materiality_type == "om":
                    base = worksheet_d9d2b44.overall_materiality
                else:
                    base = worksheet_d9d2b44.performance_materiality

                if abs(balance) >= base:
                    materiality = "m"

                document.materiality = materiality

                if document.use_specific_materiality:
                    materiality = "m"

            document.final_materiality = materiality
            document.balance = balance

    worksheet_id = fields.Many2one(
        string="# WS-6DDDA0E",
        comodel_name="general_audit_ws_6dcda0e",
        required=True,
        ondelete="cascade",
        help=(
            "Specific Materiality worksheet that owns this mapping line. "
            "Deleting the worksheet will remove the mappings."
        ),
    )
    standard_detail_id = fields.Many2one(
        string="Standard Detail",
        comodel_name="general_audit.standard_detail",
        required=True,
        ondelete="restrict",
        help=(
            "Standard financial statement detail (e.g., account or type) "
            "being assessed for materiality."
        ),
    )
    currency_id = fields.Many2one(
        string="Currency",
        comodel_name="res.currency",
        related="standard_detail_id.currency_id",
        store=True,
        help="Currency for amounts, derived from the related standard detail.",
    )
    type_id = fields.Many2one(
        string="Account Type",
        comodel_name="client_account_type",
        related="standard_detail_id.type_id",
        store=True,
        help="Account type derived from the related standard detail.",
    )
    sequence = fields.Integer(
        string="Sequence",
        related="standard_detail_id.sequence",
        store=True,
        help="Display order inherited from the standard detail.",
    )
    balance = fields.Monetary(
        string="Balance",
        compute="_compute_materiality",
        compute_sudo=True,
        related=False,
        store=True,
        currency_field="currency_id",
        help=(
            "Calculated balance used to evaluate materiality. Source "
            "depends on the worksheet's base amount setting."
        ),
    )
    materiality = fields.Selection(
        string="Materiality",
        selection=[("m", "Material"), ("im", "Immaterial")],
        compute="_compute_materiality",
        store=True,
        help=(
            "Computed materiality classification based on the balance "
            "compared to the base threshold."
        ),
    )
    use_specific_materiality = fields.Boolean(
        string="Use Specific Materiality",
        default=False,
        help=(
            "When enabled, this line is considered Material regardless of "
            "the computed classification."
        ),
    )
    specific_materiality = fields.Monetary(
        string="Specific Materiality",
        required=True,
        default=0.0,
        currency_field="currency_id",
        help=(
            "Specific threshold to apply for this line when using specific "
            "materiality."
        ),
    )
    final_materiality = fields.Selection(
        string="Final Materiality",
        selection=[("m", "Material"), ("im", "Immaterial")],
        compute="_compute_materiality",
        store=True,
        help=(
            "Final materiality after considering the 'Use Specific "
            "Materiality' setting."
        ),
    )
    specific_materiality_reason = fields.Text(
        string="Specific Materiality Reason",
        help="Reason and justification for applying specific materiality.",
    )

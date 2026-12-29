# Copyright 2022 OpenSynergy Indonesia
# Copyright 2022 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from odoo.addons.ssi_decorator import ssi_decorator


class GeneralAuditWSd4289e4(models.Model):
    """
    WS: Ratio Analysis (d4289e4) — ISA 315 / SA 315.

    Computes **financial ratios** for the current audit period and compares
    them with prior-period audited figures and industry averages, fulfilling
    the requirement under ISA 315 / SA 315 to perform analytical procedures
    during risk assessment.

    Ratio categories supported:

    * **Liquidity** — current ratio, quick ratio, cash ratio.
    * **Activity** — receivable days, inventory days, payable days.
    * **Profitability** — gross margin, net margin, return on assets/equity.
    * **Solvency** — debt-to-equity, interest coverage.

    Each ratio is defined in the ``client_financial_ratio`` master using a
    Python formula that references account balances via``trial_balance_computation_item``.
    The worksheet auto-populates ``ratio_ids`` from the ratio master
    (``action_load_ratio``) and then executes each ratio's formula to compute
    End Period, Extrapolation, Interim, Previous, and Audited figures.

    Unusual ratios or significant changes from prior year are indicators of
    potential material misstatement that should be investigated further.
    """

    _name = "general_audit_ws_d4289e4"
    _description = "Preliminary Analytic Procedure - Ratio Analysis (d4289e4)"
    _inherit = [
        "general_audit_worksheet_mixin",
    ]
    _type_xml_id = (
        "ssi_general_audit_worksheet_preliminary_analytic_procedure."
        "worksheet_type_d4289e4"
    )

    base_amount_source = fields.Selection(
        string="Balance Type",
        selection=[
            ("extrapolation", "Extrapolation"),
            ("end_period", "End Period"),
        ],
        required=False,
        readonly=True,
        states={
            "open": [
                ("readonly", False),
                ("required", True),
            ],
        },
        help=(
            "Select which balance to use as the basis for the current ratio "
            "display: Extrapolation (forecasted) or End Period (actual)."
        ),
    )
    ratio_ids = fields.One2many(
        string="Ratio Ratio",
        comodel_name="general_audit_ws_d4289e4.ratio",
        inverse_name="worksheet_id",
        readonly=True,
        states={
            "open": [
                ("readonly", False),
            ],
        },
        help="All ratio lines computed for this worksheet.",
    )
    liquidity_ratio_ids = fields.One2many(
        string="Liquidity Ratio",
        comodel_name="general_audit_ws_d4289e4.ratio",
        inverse_name="worksheet_id",
        readonly=True,
        states={
            "open": [
                ("readonly", False),
            ],
        },
        domain=[
            ("financial_ratio_id.category", "=", "liquidity"),
        ],
        help="Filtered view of liquidity ratios only.",
    )
    activity_ratio_ids = fields.One2many(
        string="Activity Ratio",
        comodel_name="general_audit_ws_d4289e4.ratio",
        inverse_name="worksheet_id",
        readonly=True,
        states={
            "open": [
                ("readonly", False),
            ],
        },
        domain=[
            ("financial_ratio_id.category", "=", "activity"),
        ],
        help="Filtered view of activity ratios only.",
    )
    solvency_ratio_ids = fields.One2many(
        string="Solvency Ratio",
        comodel_name="general_audit_ws_d4289e4.ratio",
        inverse_name="worksheet_id",
        readonly=True,
        states={
            "open": [
                ("readonly", False),
            ],
        },
        domain=[
            ("financial_ratio_id.category", "=", "solvency"),
        ],
        help="Filtered view of solvency ratios only.",
    )
    profitability_ratio_ids = fields.One2many(
        string="Profitability Ratio",
        comodel_name="general_audit_ws_d4289e4.ratio",
        inverse_name="worksheet_id",
        readonly=True,
        states={
            "open": [
                ("readonly", False),
            ],
        },
        domain=[
            ("financial_ratio_id.category", "=", "profitability"),
        ],
        help="Filtered view of profitability ratios only.",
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
Context: Reload or compute ratio analysis
Database ID: %s
Problem: Worksheet %s is waiting for approval or done
Solution: Cancel or restart the worksheet first
""" % (
                    record.id,
                    record.name,
                )
                raise UserError(_(error_message))

    def action_compute_ratio(self):
        self._check_worksheet_unlocked()
        for record in self:
            record._recompute_computation()

    def action_reload_ratio(self):
        self._check_worksheet_unlocked()
        for record in self:
            record._reload_ratio()
            record._recompute_computation()

    def _reload_ratio(self):
        self.ensure_one()
        all_ratios = self.env["client_financial_ratio"].search([])
        existing_ratios = self.ratio_ids.mapped("financial_ratio_id")

        to_be_added = all_ratios - existing_ratios
        to_be_removed = existing_ratios - all_ratios

        for ratio in to_be_removed:
            line = self.ratio_ids.filtered(lambda r: r.financial_ratio_id == ratio)
            line.unlink()

        for ratio in to_be_added:
            self.env["general_audit_ws_d4289e4.ratio"].create(
                {
                    "worksheet_id": self.id,
                    "financial_ratio_id": ratio.id,
                }
            )

    @api.onchange(
        "base_amount_source",
        "general_audit_id",
    )
    def onchange_recompute_ratio_ids(self):
        if self.general_audit_id:
            self._recompute_computation()

    @ssi_decorator.post_confirm_action()
    def _recompute_computation(self):
        self.ensure_one()
        additional_dict = self._get_additional_dict()
        for computation in self.ratio_ids:
            additionaldict = computation._recompute(additional_dict)
            additional_dict = additionaldict

        self.general_audit_id._recompute_extrapolation_computation()

    def _get_additional_dict(self):
        self.ensure_one()
        result = {"account_type": {}, "account_group": {}, "computation": {}}
        # Load general audit's standard detail to dict
        for data in self.general_audit_id.standard_detail_ids:
            result["account_type"].update(
                {
                    data.type_id.code: {
                        "extrapolation": data.extrapolation_balance,
                        "extrapolation_avg": data.extrapolation_avg,
                        "end_period": data.home_statement_balance,
                        "end_period_avg": data.home_statement_avg,
                        "interim": data.interim_balance,
                        "interim_avg": data.interim_avg,
                        "audited": data.audited_balance,
                        "audited_avg": data.audited_avg,
                        "previous": data.previous_balance,
                    },
                }
            )

        # Load general audit's group summary to dict
        for data in self.general_audit_id.group_detail_ids:
            result["account_group"].update(
                {
                    data.group_id.code: {
                        "extrapolation": data.extrapolation_balance,
                        "extrapolation_avg": data.extrapolation_avg,
                        "end_period": data.home_statement_balance,
                        "end_period_avg": data.home_statement_avg,
                        "interim": data.interim_balance,
                        "interim_avg": data.interim_avg,
                        "audited": data.audited_balance,
                        "audited_avg": data.audited_avg,
                        "previous": data.previous_balance,
                    },
                }
            )

        # Load general audit's computation to dict
        for data in self.general_audit_id.computation_ids:
            result["computation"].update(
                {
                    data.computation_item_id.code: {
                        "extrapolation": data.extrapolation_amount,
                        "extrapolation_avg": data.extrapolation_avg_amount,
                        "end_period": data.home_amount,
                        "end_period_avg": data.home_avg_amount,
                        "interim": data.interim_amount,
                        "interim_avg": data.interim_avg_amount,
                        "audited": data.audited_amount,
                        "audited_avg": data.audited_avg_amount,
                        "previous": data.previous_amount,
                    },
                }
            )
        return result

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
                self.type_id.display_name,
                self.id,
                self.base_amount_source,
                self.display_name,
            )
            raise ValidationError(_(error_message))

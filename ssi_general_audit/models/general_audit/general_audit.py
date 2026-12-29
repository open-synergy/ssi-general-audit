# Copyright 2022 OpenSynergy Indonesia
# Copyright 2022 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).
# pylint: disable=W8106
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.osv import expression

from odoo.addons.ssi_decorator import ssi_decorator


class GeneralAudit(models.Model):
    """
    General Audit (Audit Umum).

    Dokumen transaksional utama yang merepresentasikan satu engagement audit umum
    (general audit) sesuai standar ISA / SA Indonesia. Satu record ``general_audit``
    menjadi induk dari seluruh proses audit: pemetaan akun klien, neraca saldo,
    jurnal penyesuaian, worksheet, serta laporan hasil audit.

    Alur status: draft → open → confirm → done (memerlukan approval untuk done).

    Relasi penting:
    - ``partner_id``          : klien yang diaudit
    - ``home_trial_balance_id``: neraca saldo periode berjalan
    - ``interim_trial_balance_id``: neraca saldo interim (jika ada)
    - ``previous_trial_balance_id``: neraca saldo periode sebelumnya
    - ``worksheet_ids``       : seluruh worksheet yang terkait
    - ``adjustment_entry_ids``: seluruh jurnal penyesuaian audit
    """

    _name = "general_audit"
    _description = "General Audit"
    # Worksheet type "Worksheet" (b26d482): the first worksheet after
    # Adjusting Journal Entry that receives accounts added later. Its
    # sequence is read when needed, so a re-ordering of worksheet types
    # moves the cut-off with it.
    _reload_account_restrict_models = [
        ("general_audit_ws_b26d482.detail", "detail_id"),
        ("general_audit_ws_f9f3299.detail", "detail_id"),
        ("general_audit_ws_f9a2c3d.detail", "audit_detail_id"),
    ]
    _add_account_cutoff_type_xmlid = (
        "ssi_general_audit_worksheet_lead_schedule.worksheet_type_b26d482"
    )
    _inherit = [
        "mixin.transaction_done",
        "mixin.transaction_confirm",
        "mixin.transaction_open",
        "mixin.transaction_cancel",
        "mixin.transaction_partner",
        "mixin.single_operating_unit",
    ]

    # Attributes related to multiple approval
    _approval_from_state = "draft"
    _approval_to_state = "done"
    _approval_state = "confirm"
    _after_approved_method = "action_done"

    # Attributes related to add element on view automatically
    _automatically_insert_view_element = True

    # Attributes related to add element on form view automatically
    _automatically_insert_multiple_approval_page = True
    _automatically_insert_done_policy_fields = False
    _automatically_insert_done_button = False

    _statusbar_visible_label = "draft,open,confirm,done"

    _policy_field_order = [
        "open_ok",
        "confirm_ok",
        "approve_ok",
        "reject_ok",
        "restart_approval_ok",
        "cancel_ok",
        "restart_ok",
        "done_ok",
        "manual_number_ok",
    ]
    _header_button_order = [
        "action_open",
        "action_confirm",
        "action_approve_approval",
        "action_reject_approval",
        "action_done",
        "%(ssi_transaction_cancel_mixin.base_select_cancel_reason_action)d",
        "action_restart",
    ]

    # Attributes related to add element on search view automatically
    _state_filter_order = [
        "dom_draft",
        "dom_open",
        "dom_confirm",
        "dom_reject",
        "dom_open",
        "dom_done",
        "dom_cancel",
    ]

    _create_sequence_state = "open"

    title = fields.Char(
        string="Title",
        default="-",
        required=True,
        copy=False,
        readonly=True,
        states={"draft": [("readonly", False)]},
        help="Title of the General Audit engagement.",
    )
    partner_id = fields.Many2one(
        string="Client",
    )
    date = fields.Date(
        string="Date",
        required=True,
        readonly=True,
        states={
            "draft": [
                ("readonly", False),
            ],
        },
        copy=False,
        default=fields.Date.context_today,
        help="Audit period date.",
    )
    date_start = fields.Date(
        string="Start Date",
        required=True,
        readonly=True,
        states={"draft": [("readonly", False)]},
        help="Audit period start date.",
    )
    date_end = fields.Date(
        string="End Date",
        required=True,
        readonly=True,
        states={"draft": [("readonly", False)]},
        help="Audit period end date.",
    )
    need_interim = fields.Boolean(
        string="Need Interim",
        required=True,
        readonly=True,
        states={"draft": [("readonly", False)]},
        help="If enabled, an interim trial balance will be prepared.",
    )
    interim_date_start = fields.Date(
        string="Interim Start Date",
        required=False,
        readonly=True,
        states={"draft": [("readonly", False)]},
        help="Start date for the interim period (if applicable).",
    )
    interim_date_end = fields.Date(
        string="Interim End Date",
        required=False,
        readonly=True,
        states={"draft": [("readonly", False)]},
        help="End date for the interim period (if applicable).",
    )
    need_previous = fields.Boolean(
        string="Need Previous",
        required=True,
        readonly=True,
        states={"draft": [("readonly", False)]},
        help="If enabled, balances for the previous period are required.",
    )
    previous_date_start = fields.Date(
        string="Previous Start Date",
        required=False,
        readonly=True,
        states={"draft": [("readonly", False)]},
        help="Start date of the previous period (if applicable).",
    )
    previous_date_end = fields.Date(
        string="Previous End Date",
        required=False,
        readonly=True,
        states={"draft": [("readonly", False)]},
        help="End date of the previous period (if applicable).",
    )
    currency_id = fields.Many2one(
        string="Currency",
        comodel_name="res.currency",
        default=lambda self: self._default_currency_id(),
        required=True,
        readonly=True,
        states={"draft": [("readonly", False)]},
        ondelete="restrict",
        help="Currency used for the audit balances and reports.",
    )
    account_type_set_id = fields.Many2one(
        string="Account Type Set",
        comodel_name="client_account_type_set",
        required=True,
        readonly=True,
        states={"draft": [("readonly", False)]},
        ondelete="restrict",
        help="Configured set of account types used in this audit.",
    )
    closing_type_id = fields.Many2one(
        string="Closing Type",
        comodel_name="general_audit_closing_type",
        readonly=True,
        states={
            "draft": [("readonly", False)],
            "open": [("readonly", False)],
        },
        ondelete="restrict",
        help="Closing type whose mappings generate the closing lines.",
    )
    closing_line_ids = fields.One2many(
        string="Closing Line(s)",
        comodel_name="general_audit.closing_line",
        inverse_name="general_audit_id",
        domain=[("period", "=", "current")],
        context={"default_period": "current"},
        readonly=True,
        help="Closing journal lines of the current period, generated from "
        "the closing type.",
    )
    previous_closing_line_ids = fields.One2many(
        string="Previous Closing Line(s)",
        comodel_name="general_audit.closing_line",
        inverse_name="general_audit_id",
        domain=[("period", "=", "previous")],
        context={"default_period": "previous"},
        readonly=True,
        help="Closing journal lines of the previous period. Filled "
        "only when the audit has a previous trial balance.",
    )
    financial_accounting_standard_id = fields.Many2one(
        string="Financial Accounting Standard",
        comodel_name="accountant.financial_accounting_standard",
        required=True,
        readonly=True,
        states={"draft": [("readonly", False)]},
        ondelete="restrict",
        help="Accounting standard (e.g., IFRS, GAAP) applied in this audit.",
    )
    opinion_id = fields.Many2one(
        string="Opinion",
        comodel_name="accountant.opinion",
        readonly=True,
        states={"open": [("readonly", False)]},
        help="Audit opinion to be issued for the engagement.",
    )
    opinion_date = fields.Date(
        string="Opinion Date",
        readonly=True,
        states={"open": [("readonly", False)]},
        ondelete="restrict",
        help="Date when the audit opinion is issued.",
    )
    accountant_id = fields.Many2one(
        string="CPA",
        comodel_name="res.partner",
        domain=[
            ("is_company", "=", False),
            ("parent_id", "=", False),
            ("cpa_license", "!=", False),
        ],
        required=True,
        readonly=True,
        states={"draft": [("readonly", False)]},
        ondelete="restrict",
        help="Lead accountant in charge of the audit.",
    )
    service_id = fields.Many2one(
        string="Service",
        comodel_name="accountant.service",
        default=lambda self: self._default_service_id(),
        ondelete="restrict",
        help=(
            "Accountant service this engagement is classified under "
            "(e.g., Historical Audit Services, Historical Review "
            "Services). Not required, since existing engagements may "
            "not have this set yet; used downstream to derive report "
            "numbering such as the LAI Number."
        ),
    )
    team_allocation_user_ids = fields.Many2many(
        string="Teams",
        comodel_name="res.users",
        compute="_compute_team_allocation_user_ids",
        compute_sudo=True,
        help=(
            "Users linked to employees assigned as team members "
            "in the team allocations for this General Audit engagement."
        ),
        store=True,
        relation="general_audit_team_allocation_user_rel",
        column1="general_audit_id",
        column2="user_id",
    )
    num_of_consecutive_audit_firm = fields.Integer(
        string="Num. of Consecutive Audit (Firm)",
        required=True,
        readonly=True,
        states={"draft": [("readonly", False)]},
        help="Number of consecutive audits performed by the same firm.",
    )
    num_of_consecutive_audit_accountant = fields.Integer(
        string="Num. of Consecutive Audit (Accountant)",
        required=True,
        readonly=True,
        states={"draft": [("readonly", False)]},
        help="Number of consecutive audits performed by the same accountant.",
    )
    restatement_option = fields.Selection(
        string="Restatement Option",
        selection=[
            ("no", "Not a restatement"),
            ("internal", "Restated audit exist in Odoo"),
            ("external", "Restated audit does not exist in Odoo"),
        ],
        required=True,
        default="no",
        readonly=True,
        states={"draft": [("readonly", False)]},
        help="Indicate whether the audit is a restatement and where it is kept.",
    )
    previous_audit_id = fields.Many2one(
        string="Previous # Audit",
        comodel_name="general_audit",
        readonly=True,
        states={"draft": [("readonly", False)]},
        ondelete="restrict",
        help="Link to the previous audit document in the system.",
    )
    previous_audit = fields.Char(
        string="Previous Audit",
        readonly=True,
        states={"draft": [("readonly", False)]},
        help="Reference number or description of the previous audit (external).",
    )
    audit_fee = fields.Monetary(
        string="Audit Fee",
        currency_field="currency_id",
        required=False,
        default=0.0,
        readonly=True,
        states={"draft": [("readonly", False)]},
        help="Agreed audit fee, expressed in the audit currency.",
    )
    required_worksheet_type_ids = fields.Many2many(
        string="Required Worksheet Type(s)",
        comodel_name="general_audit_worksheet_type",
        relation="rel_general_audit_2_required_worksheet_type",
        column1="general_audit_id",
        column2="worksheet_type_id",
        readonly=True,
        states={"draft": [("readonly", False)]},
        help="Worksheet types that must be completed for this audit.",
    )
    additional_worksheet_type_ids = fields.Many2many(
        string="Additional Worksheet Type(s)",
        comodel_name="general_audit_worksheet_type",
        relation="rel_general_audit_2_additional_worksheet_type",
        column1="general_audit_id",
        column2="worksheet_type_id",
        readonly=True,
        states={"draft": [("readonly", False)]},
        help="Optional worksheet types included for this audit.",
    )
    worksheet_ids = fields.One2many(
        string="Worksheets",
        comodel_name="general_audit_worksheet",
        inverse_name="general_audit_id",
        readonly=True,
        help="Worksheet documents created for this audit.",
    )
    worksheet_control_ids = fields.One2many(
        string="Controls",
        comodel_name="general_audit.worksheet_control",
        inverse_name="general_audit_id",
        readonly=True,
        help="Controls for ensuring required and additional worksheets are met.",
    )
    worksheet_summary_ids = fields.One2many(
        string="Worksheet Summary",
        comodel_name="general_audit.worksheet_summary",
        inverse_name="general_audit_id",
        readonly=True,
        help="Summary of worksheet types and their statuses for this audit.",
    )
    trial_balance_ids = fields.One2many(
        string="Trial Balance",
        comodel_name="client_trial_balance",
        inverse_name="general_audit_id",
        readonly=True,
        help="Trial balance documents prepared within this audit.",
    )
    home_trial_balance_id = fields.Many2one(
        string="# End Period Trial Balance",
        comodel_name="client_trial_balance",
        compute="_compute_trial_balance_id",
        compute_sudo=True,
        store=True,
        help="Link to the end period trial balance.",
    )
    interim_trial_balance_id = fields.Many2one(
        string="# Interim Trial Balance",
        comodel_name="client_trial_balance",
        compute="_compute_trial_balance_id",
        compute_sudo=True,
        store=True,
        help="Link to the interim trial balance.",
    )
    previous_trial_balance_id = fields.Many2one(
        string="# Previous Trial Balance",
        comodel_name="client_trial_balance",
        compute="_compute_trial_balance_id",
        compute_sudo=True,
        store=True,
        help="Link to the previous period trial balance.",
    )
    account_mapping_ids = fields.One2many(
        string="Account Mappings",
        comodel_name="client_account_mapping",
        inverse_name="general_audit_id",
        help="Client account mapping documents for this audit.",
    )
    account_mapping_id = fields.Many2one(
        string="# Account Mapping",
        comodel_name="client_account_mapping",
        compute="_compute_account_mapping_id",
        compute_sudo=True,
        store=True,
        help="The active account mapping used by this audit.",
    )
    detail_ids = fields.One2many(
        string="Detail",
        comodel_name="general_audit.detail",
        inverse_name="general_audit_id",
        readonly=True,
        copy=False,
        help="Client accounts included in the General Audit scope.",
    )
    standard_detail_ids = fields.One2many(
        string="Standard Detail",
        comodel_name="general_audit.standard_detail",
        inverse_name="general_audit_id",
        readonly=True,
        copy=True,
        help="Standard account type lines used for analysis.",
    )
    group_detail_ids = fields.One2many(
        string="Group Detail",
        comodel_name="general_audit.group_detail",
        inverse_name="general_audit_id",
        readonly=True,
        copy=True,
        help="Account group lines aggregated for analysis.",
    )
    computation_ids = fields.One2many(
        string="Computations",
        comodel_name="general_audit.computation",
        inverse_name="general_audit_id",
        readonly=True,
        copy=True,
        help="Computation lines evaluated at the General Audit level.",
    )
    standard_adjustment_ids = fields.One2many(
        string="Standard Adjustment",
        comodel_name="general_audit.adjustment",
        inverse_name="general_audit_id",
        readonly=True,
        help="Summary of adjustments by account type.",
    )
    account_adjustment_ids = fields.One2many(
        string="Account Adjustment",
        comodel_name="general_audit.account_adjustment",
        inverse_name="general_audit_id",
        readonly=True,
        help="Summary of adjustments by account.",
    )
    group_adjustment_ids = fields.One2many(
        string="Group Adjustment",
        comodel_name="general_audit.group_adjustment",
        inverse_name="general_audit_id",
        readonly=True,
        help="Summary of adjustments by account group.",
    )
    adjustment_entry_ids = fields.One2many(
        string="Adjustment Entri(es)",
        comodel_name="client_adjustment_entry",
        inverse_name="general_audit_id",
        readonly=True,
        help="Adjustment entry documents created for this audit.",
    )
    aje_summary_line_ids = fields.Many2many(
        string="AJE Summaries",
        comodel_name="client_adjustment_entry.detail",
        compute="_compute_aje_summary_line_ids",
        store=False,
        compute_sudo=True,
        help="Lines of the done and corrected adjustment entries of this "
        "audit, with their impact on the financial statement categories.",
    )

    @api.depends(
        "adjustment_entry_ids",
        "adjustment_entry_ids.state",
        "adjustment_entry_ids.corrected",
        "adjustment_entry_ids.detail_ids",
    )
    def _compute_aje_summary_line_ids(self):
        """Collect the lines of the done, corrected entries of each audit.

        :return: ``None``
        """
        Detail = self.env["client_adjustment_entry.detail"]
        for record in self:
            result = Detail.browse()
            if record.id:
                result = Detail.search(
                    [
                        ("entry_id.general_audit_id", "=", record.id),
                        ("entry_id.state", "=", "done"),
                        ("entry_id.corrected", "=", True),
                    ]
                )
            record.aje_summary_line_ids = result

    aje_total_asset = fields.Monetary(
        string="Total Asset",
        compute="_compute_aje_total",
        store=False,
        compute_sudo=True,
        currency_field="currency_id",
        help="Total asset impact of the AJE Summaries lines.",
    )
    aje_total_liability = fields.Monetary(
        string="Total Liabilities",
        compute="_compute_aje_total",
        store=False,
        compute_sudo=True,
        currency_field="currency_id",
        help="Total liability impact of the AJE Summaries lines.",
    )
    aje_total_equity = fields.Monetary(
        string="Total Equities",
        compute="_compute_aje_total",
        store=False,
        compute_sudo=True,
        currency_field="currency_id",
        help="Total equity impact of the AJE Summaries lines.",
    )
    aje_total_profit_loss = fields.Monetary(
        string="Total Profit & Loss",
        compute="_compute_aje_total",
        store=False,
        compute_sudo=True,
        currency_field="currency_id",
        help="Total profit and loss impact of the AJE Summaries lines.",
    )

    @api.depends(
        "adjustment_entry_ids.state",
        "adjustment_entry_ids.corrected",
        "adjustment_entry_ids.detail_ids.debit",
        "adjustment_entry_ids.detail_ids.credit",
        "adjustment_entry_ids.detail_ids.account_id",
    )
    def _compute_aje_total(self):
        """Sum the impact columns of the AJE Summaries lines per category.

        :return: ``None``
        """
        for record in self:
            lines = record.aje_summary_line_ids
            record.aje_total_asset = sum(lines.mapped("impact_asset"))
            record.aje_total_liability = sum(lines.mapped("impact_liability"))
            record.aje_total_equity = sum(lines.mapped("impact_equity"))
            record.aje_total_profit_loss = sum(lines.mapped("impact_profit_loss"))

    account_type_ids = fields.Many2many(
        string="Account Types",
        comodel_name="client_account_type",
        compute="_compute_account_type_ids",
        store=False,
        compute_sudo=True,
        help="Account types present in this audit's standard details.",
    )
    account_ids = fields.Many2many(
        string="Accounts",
        comodel_name="client_account",
        compute="_compute_account_ids",
        store=False,
        compute_sudo=True,
        help="Client accounts included in this audit's detail lines.",
    )
    industry_id = fields.Many2one(
        string="Industry",
        comodel_name="res.partner.industry",
        readonly=True,
        states={"draft": [("readonly", False)]},
        copy=False,
        ondelete="restrict",
        help="Industry of the audited company.",
    )
    ownership_type_id = fields.Many2one(
        string="Ownership Type",
        comodel_name="company_ownership_type",
        readonly=True,
        states={"draft": [("readonly", False)]},
        copy=False,
        ondelete="restrict",
        help="Ownership type of the audited company.",
    )
    public_offering_ids = fields.Many2many(
        string="Public Offering",
        comodel_name="company_public_offering_type",
        relation="rel_general_audit_2_public_offering",
        column1="general_audit_id",
        column2="public_offering_id",
        readonly=True,
        states={"draft": [("readonly", False)]},
        copy=False,
        help="Public offering categories applicable to the company.",
    )

    @api.model
    def _get_policy_field(self):
        res = super(GeneralAudit, self)._get_policy_field()
        policy_field = [
            "confirm_ok",
            "open_ok",
            "approve_ok",
            "done_ok",
            "cancel_ok",
            "reject_ok",
            "restart_ok",
            "restart_approval_ok",
            "manual_number_ok",
        ]
        res += policy_field
        return res

    def _compute_team_allocation_user_ids(self):
        for record in self:
            record.team_allocation_user_ids = []

    @api.model
    def _default_currency_id(self):
        return self.env.user.company_id.currency_id.id

    @api.model
    def _default_service_id(self):
        """Return the id of the default accountant service, if any.

        Looked up by ``name`` -- not ``env.ref()`` -- because
        ``accountant.service`` ships no official master data in this
        module, only demo records under different names/codes.
        Silently returns ``False`` when "Historical Audit Services"
        is not configured on this instance, instead of raising, so a
        General Audit can still be created.

        :return: id of the ``accountant.service`` record named
            "Historical Audit Services", or ``False`` if none exists.
        """
        service = self.env["accountant.service"].search(
            [("name", "=", "Historical Audit Services")], limit=1
        )
        return service.id

    @api.depends(
        "account_type_set_id",
    )
    def _compute_policy(self):
        _super = super(GeneralAudit, self)
        _super._compute_policy()

    @api.depends(
        "standard_detail_ids",
        "standard_detail_ids.type_id",
    )
    def _compute_account_type_ids(self):
        for record in self:
            record.account_type_ids = record.standard_detail_ids.mapped("type_id")

    @api.depends(
        "detail_ids",
        "detail_ids.account_id",
    )
    def _compute_account_ids(self):
        for record in self:
            record.account_ids = record.detail_ids.mapped("account_id")

    @api.depends(
        "account_mapping_ids",
        "account_mapping_ids.state",
    )
    def _compute_account_mapping_id(self):
        for record in self:
            result = False
            # TODO: Check
            criteria = [("general_audit_id", "=", record.id)]
            mappings = self.env["client_account_mapping"].search(criteria)

            if len(mappings) > 0:
                result = mappings[0]
            record.account_mapping_id = result

    @api.depends(
        "trial_balance_ids",
        "trial_balance_ids.trial_balance_type",
    )
    def _compute_trial_balance_id(self):
        for document in self:
            home = interim = previous = False

            # End Period
            homes = document.trial_balance_ids.filtered(
                lambda r: r.trial_balance_type == "home"
            )
            if len(homes) > 0:
                home = homes[0]

            # Interim
            interims = document.trial_balance_ids.filtered(
                lambda r: r.trial_balance_type == "interim"
            )
            if len(interims) > 0:
                interim = interims[0]

            # Previous
            previouses = document.trial_balance_ids.filtered(
                lambda r: r.trial_balance_type == "previous"
            )
            if len(previouses) > 0:
                previous = previouses[0]

            document.home_trial_balance_id = home
            document.interim_trial_balance_id = interim
            document.previous_trial_balance_id = previous

    @api.model
    def _name_search(
        self, name, args=None, operator="ilike", limit=100, name_get_uid=None
    ):
        """Also search by client name when asked.

        Only applies when the context key ``search_by_partner`` is set, so
        typing part of the client name finds the document. A negative operator
        or an empty text keeps the default search.

        :param name: text typed by the user
        :param args: extra domain restricting the result
        :param operator: comparison operator applied to number and client
        :param limit: maximum number of records
        :param name_get_uid: user used to read the display names
        :return: list of ids of the matching documents
        """
        if (
            not self.env.context.get("search_by_partner")
            or not name
            or operator in expression.NEGATIVE_TERM_OPERATORS
        ):
            return super()._name_search(
                name,
                args=args,
                operator=operator,
                limit=limit,
                name_get_uid=name_get_uid,
            )
        domain = ["|", ("name", operator, name), ("partner_id", operator, name)]
        return self._search(
            expression.AND([domain, args or []]),
            limit=limit,
            access_rights_uid=name_get_uid,
        )

    @api.constrains("date_start", "date_end")
    def _check_date_start_end(self):
        for record in self:
            if record.date_start and record.date_end:
                strWarning = _("Date end must be greater than date start")
                if record.date_end < record.date_start:
                    raise UserError(strWarning)

    @api.constrains("interim_date_start", "interim_date_end")
    def _check_interim_date_start_end(self):
        for record in self:
            if record.interim_date_start and record.interim_date_end:
                strWarning = _(
                    "Interim Date end must be greater than Interim Date start"
                )
                if record.interim_date_end < record.interim_date_start:
                    raise UserError(strWarning)

    @api.constrains("previous_date_start", "previous_date_end")
    def _check_previous_date_start_end(self):
        for record in self:
            if record.previous_date_start and record.previous_date_end:
                strWarning = _(
                    "Previous Date end must be greater than Previous date start"
                )
                if record.previous_date_end < record.previous_date_start:
                    raise UserError(strWarning)

    @api.constrains("interim_date_start", "previous_date_end")
    def _check_previous_interim_date(self):
        for record in self:
            if record.interim_date_start and record.previous_date_end:
                strWarning = _(
                    "Interim Date start must be greater than previous Interim Date end"
                )
                if record.previous_date_end >= record.interim_date_start:
                    raise UserError(strWarning)

    @api.onchange(
        "partner_id",
    )
    def onchange_industry_id(self):
        self.industry_id = False
        if self.partner_id:
            self.industry_id = self.partner_id.industry_id

    @api.onchange(
        "partner_id",
    )
    def onchange_ownership_type_id(self):
        self.ownership_type_id = False
        if self.partner_id:
            self.ownership_type_id = self.partner_id.ownership_type_id

    @api.onchange(
        "partner_id",
    )
    def onchange_public_offering_ids(self):
        self.public_offering_ids = [(5, 0, 0)]
        if self.partner_id and self.partner_id.public_offering_ids:
            self.public_offering_ids = [(6, 0, self.partner_id.public_offering_ids.ids)]

    def action_reload_account(self):
        for record in self.sudo():
            record._reload_account()

    def action_load_worksheet_summary(self):
        for record in self.sudo():
            record._load_worksheet_summary()

    def action_open_trial_balance(self):
        for record in self.sudo():
            result = record._open_trial_balance()
        return result

    def action_open_account_mapping(self):
        for record in self.sudo():
            result = record._open_account_mapping()
        return result

    def action_open_worksheet_summary(self):
        self.ensure_one()
        action = self.env.ref(
            "ssi_general_audit.general_audit_worksheet_summary_action"
        ).read()[0]
        action["domain"] = [("general_audit_id", "=", self.id)]
        return action

    @api.constrains(
        "state",
    )
    def _constrains_state_confirm(self):
        for record in self.sudo():
            record._check_home_tb_exist()
            record._check_home_tb_done()
            record._check_previous_tb_exist()
            record._check_previous_tb_done()
            record._check_interim_tb_done()
            record._check_required_worksheet()
            record._check_additional_worksheet()

    def _check_home_tb_exist(self):
        self.ensure_one()
        if not self.home_trial_balance_id and self.state == "confirm":
            error_message = """
            Context: Confirming general audit
            Database ID: %s
            Problem: No End Period trial balance
            Solution: Create End Period trial balance
            """ % (
                self.id
            )
            raise ValidationError(_(error_message))

    def _check_home_tb_done(self):
        self.ensure_one()
        if self.state == "confirm" and self.home_trial_balance_id.state != "done":
            error_message = """
            Context: Confirming general audit
            Database ID: %s
            Problem: End Period trial balance is not finished
            Solution: Finish End Period trial balance
            """ % (
                self.id
            )
            raise ValidationError(_(error_message))

    def _check_previous_tb_exist(self):
        self.ensure_one()
        if (
            not self.previous_trial_balance_id
            and self.state == "confirm"
            and self.need_previous
        ):
            error_message = """
            Context: Confirming general audit
            Database ID: %s
            Problem: No previous trial balance
            Solution: Create previous trial balance
            """ % (
                self.id
            )
            raise ValidationError(_(error_message))

    def _check_previous_tb_done(self):
        self.ensure_one()
        if (
            self.state == "confirm"
            and self.previous_trial_balance_id.state != "done"
            and self.need_previous
        ):
            error_message = """
            Context: Confirming general audit
            Database ID: %s
            Problem: Previous trial balance is not finished
            Solution: Finish Previous trial balance
            """ % (
                self.id
            )
            raise ValidationError(_(error_message))

    def _check_interim_tb_exists(self):
        self.ensure_one()
        if (
            not self.interim_trial_balance_id
            and self.state == "confirm"
            and self.need_previous
        ):
            error_message = """
            Context: Confirming general audit
            Database ID: %s
            Problem: No interim trial balance
            Solution: Create interim trial balance
            """ % (
                self.id
            )
            raise ValidationError(_(error_message))

    def _check_interim_tb_done(self):
        self.ensure_one()
        if (
            self.interim_trial_balance_id
            and self.interim_trial_balance_id.state != "done"
            and self.state == "confirm"
            and self.need_interim
        ):
            error_message = """
            Context: Confirming general audit
            Database ID: %s
            Problem: Interim trial balance is not finished
            Solution: Finish interim trial balance
            """ % (
                self.id
            )
            raise ValidationError(_(error_message))

    def _check_required_worksheet(self):
        self.ensure_one()
        worksheet_state = True
        for worksheet in self.worksheet_control_ids:
            if worksheet.state != "done" and worksheet.required:
                worksheet_state = False
                break

        if not worksheet_state and self.state == "confirm":
            error_message = """
            Context: Confirming general audit
            Database ID: %s
            Problem: One of the required worksheet not done
            Solution: Create and finish required worksheet
            """ % (
                self.id
            )
            raise ValidationError(_(error_message))

    def _check_additional_worksheet(self):
        self.ensure_one()
        worksheet_state = True
        for worksheet in self.worksheet_control_ids:
            if (
                worksheet.state not in ["done", "cancel"]
                and not worksheet.required
                and worksheet.worksheet_id
            ):
                worksheet_state = False
                break

        if not worksheet_state and self.state == "confirm":
            error_message = """
            Context: Confirming general audit
            Database ID: %s
            Problem: One of the additional worksheet not done
            Solution: Finish or cancel additional worksheet
            """ % (
                self.id
            )
            raise ValidationError(_(error_message))

    def _open_trial_balance(self):
        self.ensure_one()
        waction = self.env.ref("ssi_general_audit.client_trial_balance_action").read()[
            0
        ]
        waction["domain"] = [("general_audit_id", "=", self.id)]
        waction["context"] = {
            "default_general_audit_id": self.id,
        }
        return waction

    def _open_account_mapping(self):
        self.ensure_one()
        waction = self.env.ref(
            "ssi_general_audit.client_account_mapping_action"
        ).read()[0]
        waction["domain"] = [("general_audit_id", "=", self.id)]
        waction["context"] = {
            "default_general_audit_id": self.id,
        }
        return waction

    def _recompute_extrapolation_computation(self):
        self.ensure_one()
        additional_dict = self._get_extrapolation_account_type_dict()
        for computation in self.computation_ids:
            additionaldict = computation._recompute_extrapolation(additional_dict)
            additional_dict = additionaldict

    def _recompute_audited_computation(self):
        self.ensure_one()
        additional_dict = self._get_audited_account_type_dict()
        for computation in self.computation_ids:
            additionaldict = computation._recompute_audited(additional_dict)
            additional_dict = additionaldict

    def _get_extrapolation_account_type_dict(self):
        self.ensure_one()
        result = {
            "account_type": {},
            "account_group": {},
        }
        for standard in self.standard_detail_ids:
            result["account_type"].update(
                {
                    standard.type_id.code: standard.adjusted_extrapolation_balance,
                }
            )
            account_group_amount = result["account_group"].get(
                standard.type_id.group_id.code, 0.0
            )
            result["account_group"].update(
                {
                    standard.type_id.group_id.code: account_group_amount
                    + standard.adjusted_extrapolation_balance,
                }
            )
        return result

    def _get_audited_account_type_dict(self):
        self.ensure_one()
        result = {
            "account_type": {},
            "account_group": {},
        }
        for standard in self.standard_detail_ids:
            result["account_type"].update(
                {
                    standard.type_id.code: standard.audited_balance,
                }
            )
            account_group_amount = result["account_group"].get(
                standard.type_id.group_id.code, 0.0
            )
            result["account_group"].update(
                {
                    standard.type_id.group_id.code: account_group_amount
                    + standard.audited_balance,
                }
            )
        return result

    def _load_worksheet_summary(self):
        self.ensure_one()
        WorksheetSummary = self.env["general_audit.worksheet_summary"]
        self.worksheet_summary_ids.unlink()

        required_types = self.required_worksheet_type_ids
        additional_types = self.additional_worksheet_type_ids

        for ws_type in required_types:
            WorksheetSummary.create(
                {
                    "general_audit_id": self.id,
                    "type_id": ws_type.id,
                    "max_worksheet": ws_type.max_number_allowed,
                    "is_required": True,
                }
            )

        for ws_type in additional_types:
            WorksheetSummary.create(
                {
                    "general_audit_id": self.id,
                    "type_id": ws_type.id,
                    "max_worksheet": ws_type.max_number_allowed,
                    "is_required": False,
                }
            )

    def _reload_account(self):
        """Synchronise the audit details with the account mapping.

        Computes the difference between the accounts of the mapping and
        the accounts of ``detail_ids``. New accounts are added to the
        audit and to every worksheet that is not ``done`` (no cut-off).
        Accounts that left the mapping are removed, but only when no
        other document uses them. All checks run before anything is
        changed. Details of unchanged accounts are never touched, and a
        second call right after the first changes nothing. Without an
        account mapping nothing is done.

        :return: True
        :raises UserError: when a removed account is still in use
        """
        self.ensure_one()
        if not self.account_mapping_id:
            return True

        target = self.account_mapping_id.detail_ids.mapped("account_id")
        current = self.detail_ids.mapped("account_id")
        to_remove = current - target
        to_add = target - current

        if to_remove:
            self._check_accounts_removable(to_remove, target)
            self._remove_accounts(to_remove)
        if to_add:
            self._add_account(to_add, apply_cutoff=False)
        return True

    def _get_restrict_pairs(self):
        """Return the restricting (model, field) pairs that exist.

        Skips a pair whose model is not installed or whose field is
        not defined on it (for example after a worksheet rewrite
        dropped the field), so searching on it cannot fail.

        :return: list of ``(model_name, field_name)`` tuples
        """
        pairs = []
        for model_name, field_name in self._reload_account_restrict_models:
            if model_name not in self.env:
                continue
            if field_name not in self.env[model_name]._fields:
                continue
            pairs.append((model_name, field_name))
        return pairs

    def _check_accounts_removable(self, accounts, remaining):
        """Raise one error listing every account that cannot be removed.

        An account is blocked when a line of an adjustment entry of this
        audit uses it, when a worksheet that is ``done`` has a line for
        it, or when removing it leaves a standard detail or a group
        detail of the audit without any account.

        :param accounts: ``client_account`` recordset to remove
        :param remaining: ``client_account`` recordset the audit keeps
        :return: True when nothing blocks the removal
        :raises UserError: listing all blocked accounts and documents
        """
        self.ensure_one()
        problems = []

        entry_lines = self.env["client_adjustment_entry.detail"].search(
            [
                ("entry_id.general_audit_id", "=", self.id),
                ("account_id", "in", accounts.ids),
            ]
        )
        for line in entry_lines:
            problems.append(
                "- Account %s is used by adjustment entry %s"
                % (line.account_id.display_name, line.entry_id.display_name)
            )

        details = self.detail_ids.filtered(lambda d: d.account_id in accounts)
        for model_name, field_name in self._get_restrict_pairs():
            lines = self.env[model_name].search(
                [
                    (field_name, "in", details.ids),
                    ("worksheet_id.state", "=", "done"),
                ]
            )
            for line in lines:
                problems.append(
                    "- Account %s is used by worksheet %s that is done"
                    % (
                        line[field_name].account_id.display_name,
                        line.worksheet_id.display_name,
                    )
                )

        remaining_types = remaining.mapped("type_id")
        for standard in self.standard_detail_ids:
            if standard.type_id in accounts.mapped("type_id") and (
                standard.type_id not in remaining_types
            ):
                problems.append(
                    "- Account type %s would have no account left, "
                    "use the Standard Account button" % standard.type_id.display_name
                )
        remaining_groups = remaining_types.mapped("group_id")
        for group_detail in self.group_detail_ids:
            if group_detail.group_id in accounts.mapped("type_id.group_id") and (
                group_detail.group_id not in remaining_groups
            ):
                problems.append(
                    "- Account group %s would have no account left, "
                    "use the Standard Account button"
                    % group_detail.group_id.display_name
                )

        if problems:
            error_message = _(
                """
Context: Reload account of general audit
Database ID: %s
Problem: Some accounts cannot be removed:
%s
Solution: Keep these accounts in the account mapping
"""
                % (self.id, "\n".join(problems))
            )
            raise UserError(error_message)
        return True

    def _remove_accounts(self, accounts):
        """Remove the details of accounts that left the mapping.

        Deletes the worksheet lines that point to those details first,
        because their foreign keys restrict deletion, then the details.

        :param accounts: ``client_account`` recordset to remove
        :return: True
        """
        self.ensure_one()
        details = self.detail_ids.filtered(lambda d: d.account_id in accounts)
        for model_name, field_name in self._get_restrict_pairs():
            self.env[model_name].search([(field_name, "in", details.ids)]).unlink()
        details.unlink()
        return True

    def _get_add_account_cutoff_sequence(self):
        """Return the sequence from which worksheets receive new accounts.

        Read from the worksheet type ``_add_account_cutoff_type_xmlid``
        at call time, never stored, so it follows any change of that
        type's sequence.

        :return: the sequence, or ``False`` when the cut-off type does
            not exist (its module is not installed)
        """
        cutoff_type = self.env.ref(
            self._add_account_cutoff_type_xmlid, raise_if_not_found=False
        )
        if not cutoff_type:
            return False
        return cutoff_type.sequence

    def _add_account(self, accounts, apply_cutoff=True):
        """Add client accounts to the running audit incrementally.

        Used by ``client_adjusting_coa`` when the document is done.
        Idempotent: an account already in the audit is skipped, and
        nothing is deleted or rebuilt. Steps: account mapping line,
        ``general_audit.detail``, ``general_audit.standard_detail`` (with
        its trial balance lines) and ``general_audit.group_detail`` for
        a type or group that is new to the audit, re-link of the
        adjustment entry lines that use the accounts, then a call to
        ``_add_accounts_to_worksheet`` on each worksheet whose type
        sequence is at or after the cut-off (see
        ``_get_add_account_cutoff_sequence``) and that is not ``done``,
        found through the ``model_name`` of the worksheet type. When
        the cut-off type does not exist no worksheet is touched.

        Worksheets before the cut-off are never touched, so a type that
        is new to the audit gets no risk assessment in them, and Lead
        Schedule - Account does not list the new account.

        With ``apply_cutoff=False`` every worksheet of the audit that is
        not ``done`` receives the accounts, whatever its sequence.

        :param accounts: ``client_account`` recordset of this client
        :param apply_cutoff: restrict worksheets to those at or after
            the cut-off (default, used by Adjusting CoA)
        :return: True
        :raises UserError: when an account belongs to another client
        """
        self.ensure_one()
        self = self.sudo()
        accounts = accounts.sudo()
        if accounts.filtered(lambda a: a.partner_id != self.partner_id):
            error_message = _(
                """
Context: Add account to general audit
Database ID: %s
Problem: An account belongs to another client
Solution: Only add accounts of the client of the audit
"""
                % (self.id)
            )
            raise UserError(error_message)

        # Mapping line
        mapping = self.account_mapping_id
        if mapping:
            missing = accounts - mapping.detail_ids.mapped("account_id")
            for account in missing:
                self.env["client_account_mapping.detail"].create(
                    {
                        "mapping_id": mapping.id,
                        "account_id": account.id,
                    }
                )

        # Audit detail
        for account in accounts - self.detail_ids.mapped("account_id"):
            self.env["general_audit.detail"].create(
                {
                    "general_audit_id": self.id,
                    "account_id": account.id,
                }
            )

        # Standard detail, with trial balance lines, for a new type
        new_standard = self.env["general_audit.standard_detail"]
        for acc_type in accounts.mapped("type_id") - self.standard_detail_ids.mapped(
            "type_id"
        ):
            standard = new_standard.create(
                {
                    "general_audit_id": self.id,
                    "type_id": acc_type.id,
                }
            )
            new_standard |= standard
            for trial_balance in self.trial_balance_ids:
                self.env["client_trial_balance.standard_detail"].create(
                    {
                        "trial_balance_id": trial_balance.id,
                        "standard_detail_id": standard.id,
                    }
                )
        if new_standard:
            new_standard._compute_standard_line()
            new_standard._compute_standard_adjustment_id()
            new_standard._compute_extrapolation_balance()
            new_standard._compute_adjusted_extrapolation_balance()
            new_standard._compute_adjustment_audited_balance()
            new_standard._compute_average()

        # Group detail for a new group
        groups = accounts.mapped("type_id.group_id")
        for group in groups - self.group_detail_ids.mapped("group_id"):
            self.env["general_audit.group_detail"].create(
                {
                    "general_audit_id": self.id,
                    "group_id": group.id,
                }
            )

        # Re-link the adjustment lines that use the new accounts
        lines = self.env["client_adjustment_entry.detail"].search(
            [
                ("entry_id.general_audit_id", "=", self.id),
                ("account_id", "in", accounts.ids),
            ]
        )
        lines._compute_detail_id()

        # Worksheets at or after the cut-off, or all when not applied
        domain = [("model_name", "!=", False)]
        if apply_cutoff:
            cutoff = self._get_add_account_cutoff_sequence()
            if cutoff is False:
                return True
            domain.append(("sequence", ">=", cutoff))
        types = self.env["general_audit_worksheet_type"].search(domain)
        for worksheet_type in types:
            if worksheet_type.model_name not in self.env:
                continue
            worksheets = self.env[worksheet_type.model_name].search(
                [
                    ("general_audit_id", "=", self.id),
                    ("type_id", "=", worksheet_type.id),
                    ("state", "!=", "done"),
                ]
            )
            for worksheet in worksheets:
                worksheet._add_accounts_to_worksheet(accounts)
        return True

    def action_reload_standard_account(self):
        for record in self.sudo():
            record._reload_standard_account()

    def action_recompute_standard_account(self):
        for record in self.sudo():
            standard_detail = record.standard_detail_ids
            standard_detail._compute_standard_line()
            standard_detail._compute_standard_adjustment_id()
            standard_detail._compute_extrapolation_balance()
            standard_detail._compute_adjusted_extrapolation_balance()
            standard_detail._compute_adjustment_audited_balance()
            standard_detail._compute_average()

    def _check_locked_standard_detail(self):
        """Reject a reload that would drop types used by locked worksheets.

        A worksheet is locked while it waits for approval or is done.
        Nothing is changed by this check.

        :return: nothing
        :raises UserError: when an account type that left the account
            mapping still has lines in a locked worksheet
        """
        self.ensure_one()
        type_ids = self.account_mapping_id.mapped("detail_ids").type_id
        if not type_ids:
            return

        removed = self.standard_detail_ids.filtered(lambda d: d.type_id not in type_ids)
        problems = []
        for model_name in [
            "general_audit_ws_b32655a.vertical_horizontal_analysis",
            "general_audit_ws_6dcda0e_materiality_mapping",
            "general_audit_ws_a418d89.detail",
            "general_audit_ws_d66d87a.detail",
        ]:
            if model_name not in self.env:
                continue
            lines = self.env[model_name].search(
                [
                    ("standard_detail_id", "in", removed.ids),
                    ("worksheet_id.state", "in", ["confirm", "done"]),
                ]
            )
            for line in lines:
                problems.append(
                    "- %s is used by worksheet %s"
                    % (
                        line.standard_detail_id.type_id.display_name,
                        line.worksheet_id.display_name,
                    )
                )

        if problems:
            error_message = (
                _(
                    """
Context: Reload standard account of general audit
Database ID: %s
Problem: Some account types cannot be removed:
%s
Solution: Cancel or restart the worksheets listed above first
"""
                )
                % (self.id, "\n".join(problems))
            )
            raise UserError(error_message)

    def _reload_standard_account(self):
        """Rebuild the standard details from the account mapping.

        Lines of worksheets that wait for approval or are done are
        neither removed nor added.

        :return: nothing
        :raises UserError: when a removed account type is still used by
            a locked worksheet
        """
        self.ensure_one()
        StandardDetail = self.env["general_audit.standard_detail"]

        if self.account_mapping_id:
            self._check_locked_standard_detail()
            sd_ids = self.standard_detail_ids.ids

            # Hapus semua dependent records — pola sama seperti TB
            for tb in self.trial_balance_ids:
                tb.standard_detail_ids.unlink()
            for model_name in [
                "general_audit_ws_b32655a.vertical_horizontal_analysis",
                "general_audit_ws_6dcda0e_materiality_mapping",
            ]:
                if model_name in self.env:
                    self.env[model_name].search(
                        [
                            ("standard_detail_id", "in", sd_ids),
                            ("worksheet_id.state", "not in", ["confirm", "done"]),
                        ]
                    ).unlink()

            acc_mapping_type_ids = self.account_mapping_id.mapped("detail_ids").type_id
            mapping = {chk.type_id.id: chk for chk in self.standard_detail_ids}

            if acc_mapping_type_ids:
                for acc_type in acc_mapping_type_ids:
                    if acc_type.id not in mapping:
                        StandardDetail.create(
                            {
                                "general_audit_id": self.id,
                                "type_id": acc_type.id,
                            }
                        )
                    else:
                        mapping[acc_type.id].write({"type_id": acc_type.id})

                # Hapus standard_detail yang sudah tidak ada di mapping,
                # beserta dependent records yang tidak punya reload method
                for chk in self.standard_detail_ids:
                    if chk.type_id.id not in acc_mapping_type_ids.ids:
                        for model_name in [
                            "general_audit_ws_a418d89.detail",
                            "general_audit_ws_d66d87a.detail",
                        ]:
                            if model_name in self.env:
                                self.env[model_name].search(
                                    [("standard_detail_id", "=", chk.id)]
                                ).unlink()
                        chk.unlink()

                # Reload semua — pola sama seperti TB
                for tb in self.trial_balance_ids:
                    tb.action_reload_standard_detail_ids()

                # Recompute balance fields di standard_detail dulu sebelum
                # worksheet di-reload, agar analysis lines mendapat nilai benar
                standard_detail = self.standard_detail_ids
                standard_detail._compute_standard_line()
                standard_detail._compute_standard_adjustment_id()
                standard_detail._compute_extrapolation_balance()
                standard_detail._compute_adjusted_extrapolation_balance()
                standard_detail._compute_adjustment_audited_balance()
                standard_detail._compute_average()

                if "general_audit_ws_b32655a" in self.env:
                    self.env["general_audit_ws_b32655a"].search(
                        [("general_audit_id", "=", self.id)]
                    ).filtered(
                        lambda w: w.state not in ["confirm", "done"]
                    ).action_reload_analysis_ids()
                if "general_audit_ws_6dcda0e" in self.env:
                    self.env["general_audit_ws_6dcda0e"].search(
                        [("general_audit_id", "=", self.id)]
                    ).filtered(
                        lambda w: w.state not in ["confirm", "done"]
                    ).action_reload_materiality_mapping()

            self._reload_group_account()

    def action_reload_group_account(self):
        for record in self.sudo():
            record._reload_group_account()

    def action_recompute_group_account(self):
        for record in self.sudo():
            record._recompute_group_account()

    def _recompute_group_account(self):
        self.ensure_one()
        for group in self.group_detail_ids:
            group._compute_group_line()
            group._compute_extrapolation_balance()
            group._compute_adjustment_id()
            group._compute_adjustment()
            group._compute_adjustment_audited_balance()
            group._compute_average()

    def _reload_group_account(self):
        self.ensure_one()
        groups = self.detail_ids.mapped("account_id.type_id.group_id")
        Group = self.env["general_audit.group_detail"]
        self.group_detail_ids.unlink()
        for group in groups:
            Group.create(
                {
                    "general_audit_id": self.id,
                    "group_id": group.id,
                }
            )

    def action_reload_computation(self):
        for record in self.sudo():
            record._reload_computation()

    @ssi_decorator.post_open_action()
    def _reload_computation(self):
        """Add/remove computation lines to match the account type set.

        Diffs the computation items configured on
        ``account_type_set_id.computation_ids`` against the
        computation items already present on ``computation_ids``: a
        line is created for every computation item newly configured,
        and a line is removed for every computation item no longer
        configured. A line whose computation item is still configured
        is left untouched -- its ``id`` never changes. Mirrors
        ``general_audit_ws_ff42fdc._load_posture``.

        This matters because three worksheets, in other modules, hold
        a ``general_audit_computation_id`` Many2one
        (``ondelete="restrict"``) straight onto
        ``general_audit.computation``: unlinking every row
        unconditionally -- the previous behaviour -- always raised a
        FK ``RESTRICT`` violation once such a worksheet line existed,
        even when the reload only needed to ADD a newly configured
        computation item and none of the existing ones went away.

        :return: nothing; writes ``computation_ids``
        """
        self.ensure_one()
        Computation = self.env["general_audit.computation"]
        target_details = (
            self.account_type_set_id.computation_ids
            if self.account_type_set_id
            else self.env["client_account_type.computation_item"]
        )
        target_items = target_details.mapped("computation_id")
        existing_computations = self.computation_ids
        existing_items = existing_computations.mapped("computation_item_id")

        computations_to_remove = existing_computations.filtered(
            lambda c: c.computation_item_id not in target_items
        )
        if computations_to_remove:
            computations_to_remove.unlink()

        items_to_add = target_items - existing_items
        for detail in target_details.filtered(
            lambda d: d.computation_id in items_to_add
        ):
            data = {
                "general_audit_id": self.id,
                "computation_item_id": detail.computation_id.id,
                "sequence": detail.sequence,
            }
            Computation.create(data)

    def action_recompute_computation(self):
        for record in self.sudo():
            record._recompute_computation()
            record._recompute_extrapolation_computation()
            record._recompute_audited_computation()

    def _recompute_computation(self):
        self.ensure_one()
        for computation in self.computation_ids:
            computation._compute_computation()

    def _get_closing_periods(self):
        """Get the periods that receive a closing journal.

        The current period always does. The previous period does only
        when the audit has a previous trial balance.

        :return: ``["current"]`` or ``["current", "previous"]``
        :rtype: list
        """
        periods = ["current"]
        if self.previous_trial_balance_id:
            periods.append("previous")
        return periods

    def _generate_closing_lines(self):
        """Regenerate the closing lines from the closing type.

        Removes the existing closing lines of both periods, then builds
        a closing journal per period and per mapping of ``closing_type_id`` in
        sequence order. Each source account with a balance is closed
        on the opposite side, and one line on the destination account
        type receives the net amount, so every journal is balanced.

        :raises UserError: if the audit has no closing type
        :return: nothing; ``closing_line_ids`` is replaced
        """
        self.ensure_one()
        if not self.closing_type_id:
            error_message = _(
                """
Context: Generate closing lines
Database ID: %s
Problem: Closing type is empty
Solution: Select the closing type on the General Audit
"""
                % self.id
            )
            raise UserError(error_message)
        (self.closing_line_ids | self.previous_closing_line_ids).unlink()
        ClosingLine = self.env["general_audit.closing_line"]
        for period in self._get_closing_periods():
            for mapping in self.closing_type_id.mapping_ids:
                net = 0.0
                for detail in mapping._get_closing_details(self):
                    balance = mapping._get_closing_balance(detail, period)
                    if not balance:
                        continue
                    net += balance
                    ClosingLine.create(
                        {
                            "general_audit_id": self.id,
                            "period": period,
                            "sequence": mapping.sequence,
                            "mapping_id": mapping.id,
                            "account_id": detail.account_id.id,
                            "account_type_id": detail.type_id.id,
                            "name": mapping.name,
                            "debit": balance if balance > 0 else 0.0,
                            "credit": abs(balance) if balance < 0 else 0.0,
                        }
                    )
                ClosingLine.create(
                    {
                        "general_audit_id": self.id,
                        "period": period,
                        "sequence": mapping.sequence,
                        "mapping_id": mapping.id,
                        "account_type_id": mapping.account_type_id.id,
                        "name": mapping.name,
                        "debit": abs(net) if net < 0 else 0.0,
                        "credit": net if net > 0 else 0.0,
                    }
                )

    @ssi_decorator.insert_on_form_view()
    def _insert_form_element(self, view_arch):
        if self._automatically_insert_view_element:
            view_arch = self._reconfigure_statusbar_visible(view_arch)
        return view_arch

    def copy(self, default=None):
        raise UserError(_("Duplicating this record is not allowed."))

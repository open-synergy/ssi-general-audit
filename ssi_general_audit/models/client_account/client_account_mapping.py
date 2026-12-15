# Copyright 2022 OpenSynergy Indonesia
# Copyright 2022 PT. Simetri Sinergi Indonesia
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl-3.0-standalone.html).
# pylint: disable=W8106
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from odoo.addons.ssi_decorator import ssi_decorator


class ClientAccountMapping(models.Model):
    """
    Dokumen Pemetaan Akun Klien (Client Account Mapping).

    Dokumen transaksional yang secara formal mendokumentasikan pemetaan
    antara akun-akun yang digunakan klien (``client_account``) dengan
    tipe akun standar (``client_account_type``) yang ditetapkan KAP.
    Proses pemetaan ini memerlukan approval dan menghasilkan konfigurasi
    yang digunakan selama engagement audit berlangsung.

    Alur status: draft → open → confirm → done.
    """

    _name = "client_account_mapping"
    _description = "Client Account Mapping"
    _inherit = [
        "mixin.transaction_done",
        "mixin.transaction_confirm",
        "mixin.transaction_open",
        "mixin.transaction_cancel",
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

    general_audit_id = fields.Many2one(
        string="# General Audit",
        comodel_name="general_audit",
        required=True,
        readonly=True,
        states={
            "draft": [
                ("readonly", False),
            ],
        },
        ondelete="restrict",
        help="Related General Audit document.",
    )
    partner_id = fields.Many2one(
        string="Partner",
        comodel_name="res.partner",
        related="general_audit_id.partner_id",
        compute_sudo=True,
        store=True,
        readonly=True,
        help="Client company for this audit.",
    )
    date_start = fields.Date(
        string="Start Date",
        related="general_audit_id.date_start",
        compute_sudo=True,
        store=True,
        readonly=True,
        help="Audit period start date.",
    )
    date_end = fields.Date(
        string="End Date",
        related="general_audit_id.date_end",
        compute_sudo=True,
        store=True,
        readonly=True,
        help="Audit period end date.",
    )
    need_interim = fields.Boolean(
        related="general_audit_id.need_interim",
        compute_sudo=True,
        store=True,
        readonly=True,
        help="Indicates whether an interim period is required.",
    )
    interim_date_start = fields.Date(
        string="Interim Start Date",
        related="general_audit_id.interim_date_start",
        compute_sudo=True,
        store=True,
        readonly=True,
        help="Interim period start date.",
    )
    interim_date_end = fields.Date(
        string="Interim End Date",
        related="general_audit_id.interim_date_end",
        compute_sudo=True,
        store=True,
        readonly=True,
        help="Interim period end date.",
    )
    need_previous = fields.Boolean(
        related="general_audit_id.need_previous",
        compute_sudo=True,
        store=True,
        readonly=True,
        help="Indicates whether a previous period is required.",
    )
    previous_date_start = fields.Date(
        string="Previous Start Date",
        related="general_audit_id.previous_date_start",
        compute_sudo=True,
        store=True,
        readonly=True,
        help="Previous period start date.",
    )
    previous_date_end = fields.Date(
        string="Previous End Date",
        related="general_audit_id.previous_date_end",
        compute_sudo=True,
        store=True,
        readonly=True,
        help="Previous period end date.",
    )
    currency_id = fields.Many2one(
        string="Currency",
        comodel_name="res.currency",
        related="general_audit_id.currency_id",
        compute_sudo=True,
        store=True,
        readonly=True,
        help="Currency used for this audit.",
    )
    account_type_set_id = fields.Many2one(
        string="Accoount Type Set",
        related="general_audit_id.account_type_set_id",
        compute_sudo=True,
        store=True,
        readonly=True,
        help="Account type set used to classify client accounts.",
    )
    detail_ids = fields.One2many(
        string="Account Mappings",
        comodel_name="client_account_mapping.detail",
        inverse_name="mapping_id",
        readonly=True,
        states={
            "open": [
                ("readonly", False),
            ],
        },
        help="Mapping lines between client accounts and standard account types.",
    )

    @api.depends(
        "partner_id",
        "date_start",
    )
    def _compute_load_account_ok(self):
        """Offer loading from the client's second audit period onwards.

        The first audit has no earlier mapping. A later one gets the button
        when the client already has accounts to load.
        """
        Account = self.env["client_account"]
        for record in self:
            result = False
            if record.partner_id and record.date_start:
                criteria = [
                    ("partner_id", "=", record.partner_id.id),
                    ("date_start", "<", record.date_start),
                    ("state", "!=", "cancel"),
                ]
                if self.search_count(criteria):
                    criteria = [("partner_id", "=", record.partner_id.id)]
                    result = bool(Account.search_count(criteria))
            record.load_account_ok = result

    load_account_ok = fields.Boolean(
        string="Can Load Client Accounts",
        compute="_compute_load_account_ok",
        compute_sudo=True,
        help="Set when the client has a mapping for an earlier period and accounts.",
    )

    @api.model
    def _get_policy_field(self):
        res = super(ClientAccountMapping, self)._get_policy_field()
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

    @api.depends(
        "general_audit_id",
    )
    def _compute_policy(self):
        _super = super(ClientAccountMapping, self)
        _super._compute_policy()

    @ssi_decorator.pre_confirm_check()
    def _check_mapping(self):
        for mapping in self.detail_ids:
            if not mapping.type_id:
                error_message = """
                Context: Confirming client account mapping
                Database ID: %s
                Problem: Not all account mapped to standard account
                Solution: Map all account to standard account
                """ % (
                    self.id
                )
                raise ValidationError(_(error_message))

    @ssi_decorator.insert_on_form_view()
    def _insert_form_element(self, view_arch):
        if self._automatically_insert_view_element:
            view_arch = self._reconfigure_statusbar_visible(view_arch)
        return view_arch

    @ssi_decorator.post_cancel_action()
    @ssi_decorator.post_done_action()
    def _run_general_audit_computation(self):
        self.ensure_one()
        self.general_audit_id.action_reload_account()
        self.general_audit_id.action_reload_standard_account()

    def action_load_client_accounts(self):
        """Add a line for every client account valid in the audit period.

        :return: an ``ir.actions.client`` displaying the number of
            added accounts
        """
        for record in self:
            result = record._load_client_accounts()
        return result

    def _load_client_accounts(self):
        """Create the missing mapping lines of the client's accounts.

        Only active accounts of the client whose validity overlaps the
        audit period are added. An account or account code already in the
        mapping is skipped, so existing lines are never changed and the
        action can be repeated.

        :raises UserError: when the document is not in Open status
        :return: an ``ir.actions.client`` displaying the number of
            added accounts
        """
        self.ensure_one()
        if self.state != "open":
            error_message = (
                _(
                    """
Context: Load Client Accounts
Database ID: %(id)s
Problem: The document is not in Open status
Solution: Open the document first
"""
                )
                % {"id": self.id}
            )
            raise UserError(error_message)
        mapped_accounts = self.detail_ids.mapped("account_id")
        mapped_codes = set(mapped_accounts.mapped("code"))
        accounts = (
            self.env["client_account"]
            .search([("partner_id", "=", self.partner_id.id)])
            .filtered(
                lambda account: account not in mapped_accounts
                and account.code not in mapped_codes
                and account._is_valid_for_period(self.date_start, self.date_end)
            )
        )
        self.env["client_account_mapping.detail"].create(
            [{"mapping_id": self.id, "account_id": account.id} for account in accounts]
        )
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "type": "success",
                "title": _("Load Client Accounts"),
                "message": _("%(count)s accounts added.") % {"count": len(accounts)},
                "sticky": False,
                # Closing reloads the form so the new lines show up.
                "next": {"type": "ir.actions.act_window_close"},
            },
        }

    def copy(self, default=None):
        raise UserError(_("Duplicating this record is not allowed."))

# Copyright 2022 OpenSynergy Indonesia
# Copyright 2022 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.osv import expression


class ClientAccount(models.Model):
    """
    Akun Klien (Chart of Accounts Klien).

    Menyimpan daftar akun-akun yang digunakan oleh klien yang diaudit.
    Setiap akun klien dipetakan ke satu tipe akun standar (``client_account_type``)
    sehingga dapat dianalisis dalam konteks audit. Akun-akun ini menjadi dasar
    pengisian neraca saldo klien (``client_trial_balance``) dan jurnal penyesuaian
    audit (``client_adjustment_entry``).

    Proses pemetaan akun klien ke tipe akun standar diformalkan melalui
    dokumen ``client_account_mapping`` yang memerlukan approval.
    """

    _name = "client_account"
    _inherit = [
        "mixin.master_data",
    ]
    _description = "Client Account"
    _order = "partner_id, type_id, sequence, code"
    _show_code_on_display_name = True

    sequence = fields.Integer(
        string="Sequence",
        required=True,
        default=5,
        help="Ordering within the client's chart of accounts.",
    )
    partner_id = fields.Many2one(
        string="Client",
        comodel_name="res.partner",
        domain=[
            ("is_company", "=", True),
            ("parent_id", "=", False),
        ],
        required=True,
        ondelete="restrict",
        help="Client that owns this account.",
    )
    type_id = fields.Many2one(
        string="Type",
        comodel_name="client_account_type",
        required=False,
        ondelete="restrict",
        help="Standard account type mapped to this client account.",
    )
    group_id = fields.Many2one(
        string="Account Group",
        related="type_id.group_id",
        compute_sudo=True,
        store=True,
        help="Account group derived from the selected type.",
    )
    date_start = fields.Date(
        string="Valid From",
        help="First day the account is valid. Empty means no lower limit.",
    )
    date_end = fields.Date(
        string="Valid To",
        help="Last day the account is valid. Empty means no upper limit.",
    )
    normal_balance = fields.Selection(
        related="type_id.normal_balance",
        compute_sudo=True,
        store=True,
        help="Normal balance derived from the selected type.",
    )

    receive_closing = fields.Boolean(
        string="Receive Closing",
        default=False,
        help="Tick to make this account the one that receives the closing "
        "amount of its type in the lead schedule worksheet. Only one account "
        "of a client can be ticked for each account group, and only on a type "
        "that receives a closing.",
    )

    @api.onchange(
        "type_id",
    )
    def onchange_normal_balance(self):
        self.normal_balance = False
        if self.type_id:
            self.normal_balance = self.type_id.normal_balance

    @api.onchange(
        "partner_id",
    )
    def onchange_partner_running_audit_warning(self):
        """Warn when a new account is created for a client with a running audit.

        An account created by hand is not added to the mapping and the
        general audit automatically, so the user is told the next steps.
        Nothing is returned for an existing record, an empty client or a
        client without a running (draft or open) general audit.

        :return: ``warning`` dictionary, or ``None`` when nothing to warn
        """
        self.ensure_one()
        if self._origin.id or not self.partner_id:
            return None
        audits = (
            self.env["general_audit"]
            .sudo()
            .search(
                [
                    ("partner_id", "=", self.partner_id.id),
                    ("state", "in", ("draft", "open")),
                ],
                order="id",
            )
        )
        if not audits:
            return None
        names = ", ".join(audits[:3].mapped("name"))
        if len(audits) > 3:
            names = _("%(names)s and %(count)s more") % {
                "names": names,
                "count": len(audits) - 3,
            }
        message = _(
            "This client has a running General Audit: %(names)s. An account "
            "created here is not added to the audit automatically. Add the "
            "account to the CoA & Mapping of the audit, then press Account "
            "on the audit."
        ) % {"names": names}
        return {
            "warning": {
                "title": _("Running General Audit"),
                "message": message,
            }
        }

    @api.constrains("receive_closing", "partner_id", "type_id")
    def _check_receive_closing(self):
        """Validate the closing receiver flag of an account.

        An account can be ticked only when its type is the destination
        type of a closing mapping, and only one account per client and
        account group can be ticked.

        :raises UserError: when the type is not a closing destination or
            another account of the same client and group is already ticked
        """
        mapping_model = self.env["general_audit_closing_type.mapping"].sudo()
        for record in self.filtered("receive_closing"):
            if not mapping_model.search_count(
                [("account_type_id", "=", record.type_id.id)]
            ):
                error_message = (
                    _(
                        """
Context: Tick Receive Closing on a client account
Database ID: %(id)s
Problem: The type of this account is not the destination of any closing mapping
Solution: Tick Receive Closing only on an account whose type receives a closing
"""
                    )
                    % {"id": record.id}
                )
                raise UserError(error_message)
            other = self.search(
                [
                    ("id", "!=", record.id),
                    ("receive_closing", "=", True),
                    ("partner_id", "=", record.partner_id.id),
                    ("group_id", "=", record.group_id.id),
                ],
                limit=1,
            )
            if other:
                error_message = (
                    _(
                        """
Context: Tick Receive Closing on a client account
Database ID: %(id)s
Problem: Account %(other)s of the same client and group already receives closing
Solution: Untick Receive Closing on account %(other)s first
"""
                    )
                    % {"id": record.id, "other": other.display_name}
                )
                raise UserError(error_message)

    @api.constrains("date_start", "date_end")
    def _check_validity_period(self):
        """Refuse a validity period that ends before it starts.

        :raises UserError: when Valid To is earlier than Valid From
        """
        for record in self:
            if not record.date_start or not record.date_end:
                continue
            if record.date_end < record.date_start:
                error_message = (
                    _(
                        """
Context: Set the validity period of a client account
Database ID: %(id)s
Problem: Valid To is before Valid From
Solution: Set Valid To on or after Valid From
"""
                    )
                    % {"id": record.id}
                )
                raise UserError(error_message)

    def _is_valid_for_period(self, date_start, date_end):
        """Tell whether the account is valid at some time in a period.

        The validity of the account must overlap the period, limits
        included; an empty date is unbounded.

        :param date_start: first day of the period, or ``False``
        :param date_end: last day of the period, or ``False``
        :return: ``True`` when the two periods overlap
        """
        self.ensure_one()
        starts_in_time = (
            not self.date_start or not date_end or self.date_start <= date_end
        )
        ends_in_time = (
            not self.date_end or not date_start or self.date_end >= date_start
        )
        return starts_in_time and ends_in_time

    @api.constrains("code")
    def _check_duplicate_code(self):
        error_msg = _("Duplicate code not allowed")
        for record in self:
            criteria = [
                ("code", "=", record.code),
                ("id", "!=", record.id),
                ("partner_id", "=", record.partner_id.id),
            ]
            count_duplicate = self.search_count(criteria)
            if count_duplicate > 0:
                raise UserError(error_msg)

    @api.model
    def _name_search(
        self, name, args=None, operator="ilike", limit=100, name_get_uid=None
    ):
        """Search client accounts by code as well as by name.

        Used by the autocomplete of every Many2one that points to
        ``client_account``, so typing part of a code finds the account.
        A negative operator or an empty text keeps the default search.

        :param name: text typed by the user
        :param args: extra domain restricting the result
        :param operator: comparison operator applied to code and name
        :param limit: maximum number of records
        :param name_get_uid: user used to read the display names
        :return: list of ids of the matching accounts
        """
        if not name or operator in expression.NEGATIVE_TERM_OPERATORS:
            return super(ClientAccount, self)._name_search(
                name,
                args=args,
                operator=operator,
                limit=limit,
                name_get_uid=name_get_uid,
            )
        domain = ["|", ("code", operator, name), ("name", operator, name)]
        return self._search(
            expression.AND([domain, args or []]),
            limit=limit,
            access_rights_uid=name_get_uid,
        )

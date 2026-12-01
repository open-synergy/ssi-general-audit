# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .client_permanent_file_item import MERGE_CONTEXT_KEY, SYSTEM_TOKEN

# Audit states in which the engagement team may work on the repository.
_CURRENT_AUDIT_STATES = ("draft", "open", "confirm", "reject")


class ClientPermanentFile(models.Model):
    """Permanent File repository of one client.

    Holds, for one company, one client and one Data Collection master item
    of type Permanent File, every file received for that item with its
    validity period (``item_ids``).  A file is attached and verified once and
    stays available to the following engagements of the client.

    Only the members of the current engagements of the client
    (``allowed_user_ids``) and the data ownership groups of the Data
    Collection worksheet may access the repository.

    Records are created through ``_get_or_create`` so that there is a single
    repository per company, client and master item.
    """

    _name = "client_permanent_file"
    _description = "Client Permanent File"
    _order = "partner_id, data_collection_id, id"

    company_id = fields.Many2one(
        string="Company",
        comodel_name="res.company",
        required=True,
        index=True,
        default=lambda self: self.env.company,
        ondelete="restrict",
        help="Company that keeps this repository.",
    )
    partner_id = fields.Many2one(
        string="Client",
        comodel_name="res.partner",
        required=True,
        index=True,
        ondelete="restrict",
        help="Client the files belong to.",
    )
    data_collection_id = fields.Many2one(
        string="Data Collection",
        comodel_name="general_audit_data_collection",
        required=True,
        index=True,
        ondelete="restrict",
        domain="[('type', '=', 'permanent_file')]",
        help="Data Collection master item (type Permanent File) of the files.",
    )
    item_ids = fields.One2many(
        string="Files",
        comodel_name="client_permanent_file.item",
        inverse_name="file_id",
        help="Files received for this repository, with their validity period.",
    )

    @api.depends(
        "company_id",
        "partner_id",
        "partner_id.permanent_file_audit_ids.company_id",
        "partner_id.permanent_file_audit_ids.state",
        "partner_id.permanent_file_audit_ids.user_id",
        "partner_id.permanent_file_audit_ids.reviewer_id",
        "partner_id.permanent_file_audit_ids.team_allocation_user_ids",
        "partner_id.permanent_file_audit_ids.worksheet_ids"
        ".permanent_file_ws_ids.user_id",
        "partner_id.permanent_file_audit_ids.worksheet_ids"
        ".permanent_file_ws_ids.reviewer_id",
    )
    def _compute_allowed_user_ids(self):
        """Collect the team of the current engagements of the client.

        The team is made of the responsible user, the reviewer and the
        allocated team of every audit of the client, in the same company,
        in state draft, open, confirm or reject, plus the responsible user
        and reviewer of the Data Collection worksheets of those audits.
        """
        for record in self:
            audits = record._get_current_audits()
            worksheets = record._get_current_worksheets(audits)
            result = (
                audits.mapped("user_id")
                | audits.mapped("reviewer_id")
                | audits.mapped("team_allocation_user_ids")
                | worksheets.mapped("user_id")
                | worksheets.mapped("reviewer_id")
            )
            record.allowed_user_ids = result

    allowed_user_ids = fields.Many2many(
        string="Allowed Users",
        comodel_name="res.users",
        relation="rel_client_permanent_file_2_allowed_user",
        column1="file_id",
        column2="user_id",
        compute="_compute_allowed_user_ids",
        compute_sudo=True,
        store=True,
        help=(
            "Team members of the current engagements of the client. They "
            "may access the files of this repository."
        ),
    )

    def name_get(self):
        """Name the repository after its client and master item.

        :return: list of ``(id, display name)`` pairs
        :rtype: list
        """
        return [
            (
                record.id,
                "%s - %s"
                % (
                    record.partner_id.display_name,
                    record.data_collection_id.display_name,
                ),
            )
            for record in self
        ]

    @api.constrains("company_id", "partner_id", "data_collection_id")
    def _check_unique_repository(self):
        """Allow one repository per company, client and master item.

        :raises ValidationError: if another repository has the same company,
            client and master item
        """
        for record in self.sudo():
            criteria = [
                ("id", "!=", record.id),
                ("company_id", "=", record.company_id.id),
                ("partner_id", "=", record.partner_id.id),
                ("data_collection_id", "=", record.data_collection_id.id),
            ]
            if self.sudo().search_count(criteria):
                error_message = (
                    _(
                        """
Context: Save a Permanent File repository
Database ID: %s
Problem: A repository already exists for this client and master item
Solution: Use the existing repository
"""
                    )
                    % (record.id,)
                )
                raise ValidationError(error_message)

    @api.constrains("data_collection_id")
    def _check_data_collection_type(self):
        """Accept only master items of type Permanent File.

        :raises ValidationError: if the master item has another type
        """
        for record in self.sudo():
            if record.data_collection_id.type != "permanent_file":
                error_message = (
                    _(
                        """
Context: Save a Permanent File repository
Database ID: %s
Problem: Data Collection %s is not of type Permanent File
Solution: Select a Data Collection of type Permanent File
"""
                    )
                    % (record.id, record.data_collection_id.display_name)
                )
                raise ValidationError(error_message)

    @api.model
    def _get_or_create(self, partner, data_collection, company=None):
        """Return the repository of a client and master item.

        The repository is looked up as superuser, so that a repository the
        current user cannot see is never duplicated, and is created when it
        does not exist yet.

        :param partner: ``res.partner`` record of the client
        :param data_collection: ``general_audit_data_collection`` record of
            type Permanent File
        :param company: ``res.company`` record, the current company if empty
        :return: the repository, in the environment of the caller
        :rtype: recordset
        """
        company = company or self.env.company
        record = self.sudo().search(
            [
                ("company_id", "=", company.id),
                ("partner_id", "=", partner.id),
                ("data_collection_id", "=", data_collection.id),
            ],
            limit=1,
        )
        if not record:
            # Touch the client row: a concurrent transaction creating the same
            # repository then fails to serialize and is retried by Odoo.
            self.env.cr.execute(
                "UPDATE res_partner SET write_date = write_date WHERE id = %s",
                (partner.id,),
            )
            record = self.sudo().create(
                {
                    "company_id": company.id,
                    "partner_id": partner.id,
                    "data_collection_id": data_collection.id,
                }
            )
        return self.browse(record.id)

    def _get_current_audits(self):
        """Return the audits whose team may work on this repository.

        Extension point: override to change which engagements are current.

        :return: ``general_audit`` records, as superuser
        :rtype: recordset
        """
        self.ensure_one()
        return (
            self.env["general_audit"]
            .sudo()
            .search(
                [
                    ("partner_id", "=", self.partner_id.id),
                    ("company_id", "=", self.company_id.id),
                    ("state", "in", list(_CURRENT_AUDIT_STATES)),
                ]
            )
        )

    def _get_current_worksheets(self, audits):
        """Return the Data Collection worksheets of the given audits.

        :param audits: ``general_audit`` records
        :return: ``general_audit_ws_f5a3cee`` records, as superuser
        :rtype: recordset
        """
        return (
            self.env["general_audit_ws_f5a3cee"]
            .sudo()
            .search([("worksheet_id.general_audit_id", "in", audits.ids)])
        )

    def _is_verifier(self, user):
        """Tell whether a user may run the actions on the files.

        A verifier is a member of the Data Collection validator group, or
        the reviewer of a current audit or Data Collection worksheet of the
        client.

        :param user: ``res.users`` record
        :return: ``True`` if the user is a verifier
        :rtype: bool
        """
        self.ensure_one()
        if user.has_group(
            "ssi_general_audit_worksheet_client_package."
            "general_audit_ws_f5a3cee_validator_group"
        ):
            return True
        audits = self._get_current_audits()
        worksheets = self._get_current_worksheets(audits)
        return user in (audits.mapped("reviewer_id") | worksheets.mapped("reviewer_id"))

    def _is_action_user(self, user):
        """Tell whether a user may retire, replace and void the files.

        These are the verifiers, plus the responsible user of a current audit
        or Data Collection worksheet of the client.

        :param user: ``res.users`` record
        :return: ``True`` if the user may run those actions
        :rtype: bool
        """
        self.ensure_one()
        if self._is_verifier(user):
            return True
        audits = self._get_current_audits()
        worksheets = self._get_current_worksheets(audits)
        return user in (audits.mapped("user_id") | worksheets.mapped("user_id"))

    @api.model
    def _merge_partner_files(self, partners):
        """Merge the duplicated repositories of merged partners.

        For every company and master item, the files are moved to the oldest
        repository and the emptied ones are deleted.  No file is lost; two
        files with the same content may then overlap in one repository.  The
        allowed users are recomputed because the merge changes the client of
        the repositories and audits without going through the ORM.

        :param partners: ``res.partner`` records that survived the merge
        """
        records = self.sudo().search([("partner_id", "in", partners.ids)], order="id")
        groups = {}
        for record in records:
            key = (
                record.company_id.id,
                record.partner_id.id,
                record.data_collection_id.id,
            )
            groups.setdefault(key, self.sudo().browse())
            groups[key] |= record
        kept = self.sudo().browse()
        for duplicates in groups.values():
            target = duplicates[0]
            others = duplicates - target
            others.mapped("item_ids").with_context(
                **{MERGE_CONTEXT_KEY: SYSTEM_TOKEN}
            )._system_write({"file_id": target.id})
            others.invalidate_cache(["item_ids"])
            others.unlink()
            kept |= target
        if kept:
            self.env.add_to_compute(self._fields["allowed_user_ids"], kept)
            kept.flush()

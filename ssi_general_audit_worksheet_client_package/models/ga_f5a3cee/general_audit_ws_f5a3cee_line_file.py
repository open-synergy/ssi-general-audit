# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from ..client_permanent_file_item import SYSTEM_CONTEXT_KEY, SYSTEM_TOKEN

# Fields of a file that point to its line; exactly one of them is filled.
_LINE_FIELDS = ("primary_id", "current_id", "detail_line_id")
# Fields filled by the actions only: they must be empty on a new file.
_VERIFICATION_FIELDS = ("verified_by_id", "verified_date", "self_verified")
# Fields that a direct write can never change.
_PROTECTED_FIELDS = (
    set(_VERIFICATION_FIELDS) | set(_LINE_FIELDS) | {"state", "worksheet_id"}
)
# Fields locked once a file is verified.
_VERIFIED_LOCKED_FIELDS = {"attachment_id", "name"}
# Line models that still keep links to attachments from before the files.
_LEGACY_MODELS = (
    "general_audit_ws_f5a3cee.primary",
    "general_audit_ws_f5a3cee.current",
    "general_audit_ws_f5a3cee.permanent",
    "general_audit_ws_f5a3cee.detail_line",
)
_VALIDATOR_GROUP = (
    "ssi_general_audit_worksheet_client_package."
    "general_audit_ws_f5a3cee_validator_group"
)


class GeneralAuditWsF5a3ceeLineFile(models.Model):
    """File of a Primary, Current File or data line (f5a3cee).

    One attached document of one line.  The state belongs to the pair of
    line and document, so one attachment may be used by several lines.  A
    file is created as a draft, can be verified and have its verification
    cancelled while the worksheet is On Progress, and can be deleted while it
    is a draft.

    Anyone who may upload files to the worksheet may verify them, the own
    uploads included; cancelling a verification needs a validator or the
    reviewer.  Only the uploader, a validator or the reviewer may rename a file
    or change its content.  A file cannot take an attachment that belongs to
    another record.  The state and the verifier change only through the action
    methods.  A verified file cannot be deleted, and its attachment cannot be
    deleted or overwritten.  A line cannot hold the same content twice, and
    deleting a file also deletes its attachment when nothing else uses it.
    Read and write access follows the record rules of the worksheet.
    """

    _name = "general_audit_ws_f5a3cee.line_file"
    _description = "Data Collection (f5a3cee) - Line File"
    _order = "id"

    primary_id = fields.Many2one(
        string="Primary Line",
        comodel_name="general_audit_ws_f5a3cee.primary",
        index=True,
        copy=False,
        ondelete="cascade",
        help="Primary line of the file, if it belongs to one.",
    )
    current_id = fields.Many2one(
        string="Current File Line",
        comodel_name="general_audit_ws_f5a3cee.current",
        index=True,
        copy=False,
        ondelete="cascade",
        help="Current File line of the file, if it belongs to one.",
    )
    detail_line_id = fields.Many2one(
        string="Data Line",
        comodel_name="general_audit_ws_f5a3cee.detail_line",
        index=True,
        copy=False,
        ondelete="cascade",
        help="Data line of an account type of the file, if it belongs to one.",
    )

    @api.depends(
        "primary_id.worksheet_id",
        "current_id.worksheet_id",
        "detail_line_id.detail_id.worksheet_id",
    )
    def _compute_worksheet_id(self):
        """Take the worksheet of the line of the file."""
        for record in self:
            result = (
                record.primary_id.worksheet_id
                or record.current_id.worksheet_id
                or record.detail_line_id.detail_id.worksheet_id
            )
            record.worksheet_id = result

    worksheet_id = fields.Many2one(
        string="# Worksheet",
        comodel_name="general_audit_ws_f5a3cee",
        compute="_compute_worksheet_id",
        compute_sudo=True,
        store=True,
        index=True,
        ondelete="cascade",
        help="Data Collection worksheet of the line.",
    )
    worksheet_state = fields.Selection(
        string="Worksheet Status",
        related="worksheet_id.state",
        help="State of the worksheet of the line.",
    )
    attachment_id = fields.Many2one(
        string="Attachment",
        comodel_name="ir.attachment",
        required=True,
        index=True,
        ondelete="restrict",
        help="Attached document.",
    )
    name = fields.Char(
        string="File Name",
        required=True,
        help="Name of the document. Taken from the attachment when empty.",
    )
    state = fields.Selection(
        string="State",
        selection=[
            ("draft", "Draft"),
            ("verified", "Verified"),
        ],
        required=True,
        default="draft",
        readonly=True,
        copy=False,
        help=(
            "Draft: waiting for verification. Verified: the document has been "
            "checked and is locked."
        ),
    )
    verified_by_id = fields.Many2one(
        string="Verified By",
        comodel_name="res.users",
        readonly=True,
        copy=False,
        ondelete="restrict",
        help=(
            "User who verified the document. Empty on files completed before "
            "verification per file existed."
        ),
    )
    verified_date = fields.Datetime(
        string="Verified On",
        readonly=True,
        copy=False,
        help="Date and time of the verification.",
    )
    self_verified = fields.Boolean(
        string="Self Verified",
        readonly=True,
        copy=False,
        help="The user who verified the document also uploaded it.",
    )

    @api.depends_context("uid")
    @api.depends("worksheet_id")
    def _compute_action_access_ok(self):
        """Tell whether the current user may cancel the verification."""
        for record in self:
            result = True
            try:
                record._check_action_access()
            except AccessError:
                result = False
            record.action_access_ok = result

    action_access_ok = fields.Boolean(
        string="Can Cancel Verification",
        compute="_compute_action_access_ok",
        help="The current user may cancel the verification of this file.",
    )

    @api.depends_context("uid")
    @api.depends("worksheet_id")
    def _compute_verify_access_ok(self):
        """Tell whether the current user may verify the file."""
        for record in self:
            result = True
            try:
                record._check_verify_access()
            except AccessError:
                result = False
            record.verify_access_ok = result

    verify_access_ok = fields.Boolean(
        string="Can Verify",
        compute="_compute_verify_access_ok",
        help="The current user may verify this file.",
    )

    @api.constrains("primary_id", "current_id", "detail_line_id", "attachment_id")
    def _check_line(self):
        """Require exactly one line, and each document once per line.

        :raises ValidationError: if the file has no line or several lines, or
            its line already holds the same attachment
        """
        for record in self.sudo():
            names = [name for name in _LINE_FIELDS if record[name]]
            if len(names) != 1:
                raise ValidationError(
                    _(
                        """
Context: Save a file of a Data Collection line
Database ID: %s
Problem: A file belongs to exactly one line
Solution: Add the file from one line
"""
                    )
                    % (record.id,)
                )
            duplicate = self.sudo().search(
                [
                    ("id", "!=", record.id),
                    (names[0], "=", record[names[0]].id),
                    ("attachment_id", "=", record.attachment_id.id),
                ],
                limit=1,
            )
            if duplicate:
                raise ValidationError(
                    _(
                        """
Context: Save a file of a Data Collection line
Database ID: %s
Problem: The line already holds this attachment (%s)
Solution: Use the existing file
"""
                    )
                    % (record.id, duplicate.name)
                )

    @api.model_create_multi
    def create(self, vals_list):
        """Create draft files and link orphan attachments to the worksheet.

        :param list vals_list: values of the files to create
        :return: the created files
        :rtype: recordset
        :raises UserError: if a file is not created as a plain draft, or its
            worksheet is not On Progress
        """
        system = self._is_system_write()
        if not system:
            blocked = {
                "default_%s" % name
                for name in _PROTECTED_FIELDS.difference(_LINE_FIELDS)
            }
            context = {
                key: value
                for key, value in self.env.context.items()
                if key not in blocked
            }
            self = self.with_context(context)
        vals_list = [dict(vals) for vals in vals_list]
        for vals in vals_list:
            if not system:
                self._check_create_values(vals)
            if vals.get("attachment_id"):
                attachment = self.env["ir.attachment"].browse(vals["attachment_id"])
                if not system:
                    attachment.check("read")
                    self._check_attachment_free(attachment, vals)
                if not vals.get("name"):
                    vals["name"] = attachment.sudo().name
                self._link_orphan_attachment(attachment, vals)
        records = super().create(vals_list)
        if not system:
            records._check_worksheet_open(_("Add a file to a Data Collection line"))
            records._check_duplicate_content()
        return records

    def write(self, vals):
        """Refuse direct changes of the verification and of locked files.

        :param dict vals: values to write
        :return: result of the parent ``write``
        :rtype: bool
        :raises UserError: if a protected or locked field would change
        """
        if self._is_system_write():
            return super().write(vals)
        self.check_access_rights("write")
        self.check_access_rule("write")
        self._check_direct_write(vals)
        self._check_change_access()
        if "attachment_id" in vals and vals["attachment_id"]:
            attachment = self.env["ir.attachment"].browse(vals["attachment_id"])
            attachment.check("read")
            for record in self:
                record._check_attachment_free(
                    attachment, {"worksheet_id": record.worksheet_id.id}
                )
                self._link_orphan_attachment(
                    attachment, {"worksheet_id": record.worksheet_id.id}
                )
        result = super().write(vals)
        if vals.get("attachment_id"):
            self._check_duplicate_content()
        return result

    def unlink(self):
        """Delete draft files of worksheets that are On Progress.

        A line that loses its last file is no longer completed.

        :return: result of the parent ``unlink``
        :rtype: bool
        :raises UserError: if a file is verified or its worksheet is not On
            Progress
        """
        if not self._is_system_write():
            self.check_access_rights("unlink")
            self.check_access_rule("unlink")
        self._check_no_verified_file()
        if not self._is_system_write():
            self._check_worksheet_open(_("Delete a file of a Data Collection line"))
        records = self.sudo()
        lines = [records.mapped(name) for name in _LINE_FIELDS]
        attachments = records.mapped("attachment_id")
        result = super().unlink()
        self._remove_unused_attachments(attachments)
        for line in lines:
            line._reset_completion_without_file()
        return result

    def _check_duplicate_content(self):
        """Refuse the same file content twice on one line.

        Only the changes of users are checked, so files kept from before this
        rule stay as they are.

        :raises ValidationError: if the line holds another file with the same
            content
        """
        for record in self.sudo():
            checksum = record.attachment_id.checksum
            if not checksum:
                continue
            duplicate = (record._get_line().file_ids - record).filtered(
                lambda item: item.attachment_id.checksum == checksum
            )[:1]
            if duplicate:
                error_message = (
                    _(
                        """
Context: Save a file of a Data Collection line
Database ID: %s
Problem: The line already holds a file with the same content (%s)
Solution: Use the existing file
"""
                    )
                    % (record.id, duplicate.name)
                )
                raise ValidationError(error_message)

    @api.model
    def _remove_unused_attachments(self, attachments):
        """Delete worksheet attachments that nothing uses any more.

        An attachment is kept when another file, a Permanent File document, a
        line or a message still uses it, or when it belongs to anything else
        than a Data Collection worksheet.

        :param attachments: ``ir.attachment`` records of deleted files
        """
        attachments = attachments.sudo().exists()
        attachments = attachments.filtered(
            lambda item: item.res_model == "general_audit_ws_f5a3cee"
            and not item.res_field
        )
        if not attachments:
            return
        domain = [("attachment_id", "in", attachments.ids)]
        used = self.sudo().search(domain).mapped("attachment_id")
        items = self.env["client_permanent_file.item"].sudo()
        used |= items.search(domain).mapped("attachment_id")
        for model in _LEGACY_MODELS:
            lines = (
                self.env[model]
                .sudo()
                .search([("attachment_ids", "in", attachments.ids)])
            )
            used |= lines.mapped("attachment_ids")
        messages = (
            self.env["mail.message"]
            .sudo()
            .search([("attachment_ids", "in", attachments.ids)])
        )
        used |= messages.mapped("attachment_ids")
        (attachments - used).unlink()

    def action_verify(self):
        """Verify draft files.

        Anyone who may upload files to the worksheet may verify them, the own
        uploads included.

        :return: ``True``
        :rtype: bool
        """
        for record in self:
            record._check_verify_access()
            record.sudo()._check_worksheet_open(
                _("Verify a file of a Data Collection line")
            )
            record.sudo()._verify(record.env.user)
        return True

    def action_unverify(self):
        """Cancel the verification of files.

        :return: ``True``
        :rtype: bool
        """
        for record in self:
            record._check_action_access()
            record.sudo()._check_worksheet_open(
                _("Cancel the verification of a Data Collection file")
            )
            record.sudo()._unverify()
        return True

    def action_delete(self):
        """Delete draft files from the list of a line.

        :return: ``True``
        :rtype: bool
        """
        self.unlink()
        return True

    def action_download(self):
        """Download the document of the file.

        :return: URL action downloading the attachment
        :rtype: dict
        """
        self.ensure_one()
        self.check_access_rights("read")
        self.check_access_rule("read")
        return {
            "type": "ir.actions.act_url",
            "url": "/web/content/%s?download=true" % self.sudo().attachment_id.id,
            "target": "self",
        }

    def _get_line(self):
        """Return the line that holds the file.

        :return: the Primary, Current File or data line
        :rtype: recordset
        """
        self.ensure_one()
        record = self.sudo()
        return record.primary_id or record.current_id or record.detail_line_id

    def _verify(self, user):
        """Set a draft file to verified and record who did it.

        :param user: ``res.users`` record of the verifier
        :raises UserError: if the file is not a draft
        """
        self.ensure_one()
        operation = _("Verify a file of a Data Collection line")
        if self.state != "draft":
            self._raise_user_error(
                operation,
                _("Only a draft file can be verified"),
                _("Select a draft file"),
            )
        self_verified = self.create_uid == user
        self._system_write(
            {
                "state": "verified",
                "verified_by_id": user.id,
                "verified_date": fields.Datetime.now(),
                "self_verified": self_verified,
            }
        )
        self._get_line()._refresh_date_from_files()

    def _unverify(self):
        """Set a verified file back to draft and clear the verification.

        :raises UserError: if the file is not verified
        """
        self.ensure_one()
        if self.state != "verified":
            self._raise_user_error(
                _("Cancel the verification of a Data Collection file"),
                _("Only a verified file can be cancelled"),
                _("Select a verified file"),
            )
        self._system_write(
            {
                "state": "draft",
                "verified_by_id": False,
                "verified_date": False,
                "self_verified": False,
            }
        )
        self._get_line()._refresh_date_from_files()

    def _is_verifier(self, user):
        """Tell whether a user has the role of verifier of the file.

        :param user: ``res.users`` record
        :return: ``True`` for a Data Collection validator, or the reviewer of
            the worksheet or of its General Audit
        :rtype: bool
        """
        self.ensure_one()
        if user.has_group(_VALIDATOR_GROUP):
            return True
        worksheet = self.sudo().worksheet_id
        return user in (worksheet.reviewer_id | worksheet.general_audit_id.reviewer_id)

    def _check_action_access(self):
        """Require write access to the file and the role of verifier.

        The superuser is not restricted.

        :raises AccessError: if the record rules do not let the user change
            the file, or the user is not a verifier
        """
        self.ensure_one()
        if self.env.su:
            return
        self.check_access_rights("read")
        self.check_access_rule("write")
        if not self._is_verifier(self.env.user):
            raise AccessError(
                _(
                    """
Context: Cancel the verification of a Data Collection file
Database ID: %s
Problem: You are neither a validator nor a reviewer of this Data Collection
Solution: Ask a validator or the reviewer of the engagement
"""
                )
                % (self.id,)
            )

    def _check_verify_access(self):
        """Require write access to the file and the right to verify it.

        A user may verify when the record rules let the user change the file
        and the user may upload files or is a verifier.  The superuser is not
        restricted.

        :raises AccessError: if the record rules do not let the user change
            the file, or the user may neither upload files nor is a verifier
        """
        self.ensure_one()
        if self.env.su:
            return
        self.check_access_rights("read")
        self.check_access_rule("write")
        if self.check_access_rights("create", raise_exception=False):
            return
        if not self._is_verifier(self.env.user):
            raise AccessError(
                _(
                    """
Context: Verify a file of a Data Collection line
Database ID: %s
Problem: You may not upload files to this Data Collection
Solution: Ask a user of the engagement who may upload files
"""
                )
                % (self.id,)
            )

    def _check_worksheet_open(self, operation):
        """Require the worksheet of every file to be On Progress.

        :param str operation: operation shown in the error message
        :raises UserError: if a worksheet is not in state ``open``
        """
        for record in self.sudo():
            if record.worksheet_id.state != "open":
                record._raise_user_error(
                    operation,
                    _("The Data Collection is not On Progress"),
                    _("Change the files while the Data Collection is On Progress"),
                )

    def _check_no_verified_file(self):
        """Refuse an operation that would delete a verified file.

        The files are only named to a user who may read them: the check can
        run before the access to the deleted record is checked.

        :raises AccessError: if the user may not read a verified file
        :raises UserError: naming the verified files
        """
        verified = self.sudo().filtered(lambda item: item.state == "verified")
        if verified:
            readable = verified.sudo(False)
            readable.check_access_rights("read")
            readable.check_access_rule("read")
            verified._raise_user_error(
                _("Delete a Data Collection line or file"),
                _("These files are verified: %s") % ", ".join(verified.mapped("name")),
                _("Cancel the verification first"),
            )

    def _check_create_values(self, vals):
        """Require a new file to be a plain draft.

        :param dict vals: values of the new file
        :raises UserError: if a state or a verification value is given
        """
        filled = [name for name in _VERIFICATION_FIELDS if vals.get(name)]
        if vals.get("state", "draft") != "draft" or filled:
            self._raise_user_error(
                _("Add a file to a Data Collection line"),
                _("A new file must be a draft without verification data"),
                _("Create the draft, then use Verify"),
            )
        if vals.get("worksheet_id"):
            self._raise_user_error(
                _("Add a file to a Data Collection line"),
                _("The Data Collection is taken from the line"),
                _("Leave the Data Collection empty"),
            )

    def _check_direct_write(self, vals):
        """Refuse a direct change of protected or locked fields.

        :param dict vals: values the caller wants to write
        :raises UserError: if one of the fields may not be changed
        """
        keys = set(vals)
        operation = _("Edit a file of a Data Collection line")
        if keys & _PROTECTED_FIELDS:
            self._raise_user_error(
                operation,
                _("These fields are managed by the system: %s")
                % ", ".join(sorted(keys & _PROTECTED_FIELDS)),
                _("Use the Verify or Cancel Verification action"),
            )
        if keys & _VERIFIED_LOCKED_FIELDS:
            if self.sudo().filtered(lambda record: record.state == "verified"):
                self._raise_user_error(
                    operation,
                    _("A verified file is locked"),
                    _("Cancel the verification first"),
                )
            self._check_worksheet_open(operation)

    def _get_target_worksheet_id(self, vals):
        """Return the worksheet a file is being saved on.

        :param dict vals: values naming the worksheet or the line
        :return: id of the worksheet, ``False`` when no line is named
        :rtype: int
        """
        worksheet_id = vals.get("worksheet_id")
        for name in _LINE_FIELDS:
            line_id = vals.get(name) or self.env.context.get("default_%s" % name)
            if not worksheet_id and line_id:
                model = self._fields[name].comodel_name
                worksheet_id = self.env[model].sudo().browse(line_id).worksheet_id.id
        return worksheet_id or False

    def _check_attachment_free(self, attachment, vals):
        """Refuse an attachment that belongs to another record.

        An attachment without record is accepted, as is one already linked to
        the same worksheet, so several lines of a worksheet may share it.

        :param attachment: ``ir.attachment`` record
        :param dict vals: values naming the worksheet or the line
        :raises UserError: if the attachment belongs to another record
        """
        data = attachment.sudo()
        if not data.res_field:
            if not data.res_id:
                return
            if (
                data.res_model == "general_audit_ws_f5a3cee"
                and data.res_id == self._get_target_worksheet_id(vals)
            ):
                return
        self._raise_user_error(
            _("Add a file to a Data Collection line"),
            _("The attachment already belongs to another record"),
            _("Upload the file again"),
        )

    def _check_change_access(self):
        """Allow changes of a file to its uploader and to verifiers.

        The superuser is not restricted.

        :raises AccessError: if the user neither uploaded a file nor is a
            validator or reviewer of its worksheet
        """
        if self.env.su:
            return
        for record in self:
            if record.sudo().create_uid == self.env.user:
                continue
            if not record._is_verifier(self.env.user):
                raise AccessError(
                    _(
                        """
Context: Change a file of a Data Collection line
Database ID: %s
Problem: You did not upload this file and are neither a validator nor a \
reviewer of this Data Collection
Solution: Ask the uploader, a validator or the reviewer of the engagement
"""
                    )
                    % (record.id,)
                )

    def _link_orphan_attachment(self, attachment, vals):
        """Bind an attachment without record to the worksheet of the line.

        An attachment linked to a record is left untouched, and the write
        runs as superuser so it does not depend on who uploaded the file.

        :param attachment: ``ir.attachment`` record
        :param dict vals: values naming the worksheet or the line
        """
        orphan = attachment.sudo()
        if orphan.res_id or orphan.res_field:
            return
        worksheet_id = self._get_target_worksheet_id(vals)
        if worksheet_id:
            orphan.write(
                {"res_model": "general_audit_ws_f5a3cee", "res_id": worksheet_id}
            )

    def _raise_user_error(self, operation, problem, solution):
        """Raise a structured ``UserError`` about these files.

        :param str operation: operation the user was doing
        :param str problem: what is wrong
        :param str solution: how to fix it
        :raises UserError: always
        """
        error_message = (
            _(
                """
Context: %s
Database ID: %s
Problem: %s
Solution: %s
"""
            )
            % (
                operation,
                ", ".join(str(file_id) for file_id in self.ids),
                problem,
                solution,
            )
        )
        raise UserError(error_message)

    def _is_system_write(self):
        """Tell whether the current write comes from this module itself.

        :return: ``True`` if the context holds the private token
        :rtype: bool
        """
        return self.env.context.get(SYSTEM_CONTEXT_KEY) is SYSTEM_TOKEN

    def _system_write(self, vals):
        """Write fields that users may only change through the actions.

        :param dict vals: values to write
        :return: result of ``write``
        :rtype: bool
        """
        return (
            self.sudo().with_context(**{SYSTEM_CONTEXT_KEY: SYSTEM_TOKEN}).write(vals)
        )

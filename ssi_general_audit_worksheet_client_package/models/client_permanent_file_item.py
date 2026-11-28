# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

# Context keys honoured only when they hold SYSTEM_TOKEN.  An object cannot
# be sent over RPC, so a client cannot forge these keys.
SYSTEM_TOKEN = object()
SYSTEM_CONTEXT_KEY = "permanent_file_system_write"
MERGE_CONTEXT_KEY = "permanent_file_partner_merge"

# Fields filled by the actions only: they must be empty on a new file.
_ACTION_FIELDS = (
    "verified_by_id",
    "verified_date",
    "self_verified",
    "retire_reason",
    "retired_by_id",
    "retired_date",
    "void_reason",
    "voided_by_id",
    "voided_date",
    "replaces_id",
    "end_before_replace",
)
# Fields that a direct write can never change.
_PROTECTED_FIELDS = set(_ACTION_FIELDS) | {"state", "file_id", "checksum"}
# Fields locked once a file is verified.
_VERIFIED_LOCKED_FIELDS = {"attachment_id", "name", "date_start"}


class ClientPermanentFileItem(models.Model):
    """File of a Permanent File repository.

    One attached document with its validity period (``date_start`` to
    ``date_end``, both included, empty meaning unbounded).  A file is created
    in draft, verified once, and ends its life by being retired, replaced by
    a newer version or voided.  Files are never deleted.

    The state, the verifier and the action dates change only through the
    action methods; the attachment of a verified file cannot be deleted or
    overwritten.
    """

    _name = "client_permanent_file.item"
    _description = "Client Permanent File - File"
    _order = "file_id, date_start, id"

    file_id = fields.Many2one(
        string="Permanent File",
        comodel_name="client_permanent_file",
        required=True,
        index=True,
        ondelete="restrict",
        help="Repository this file belongs to.",
    )
    attachment_id = fields.Many2one(
        string="Attachment",
        comodel_name="ir.attachment",
        required=True,
        index=True,
        ondelete="restrict",
        help="Attached document. It is linked to this file once saved.",
    )
    checksum = fields.Char(
        string="Checksum",
        readonly=True,
        copy=False,
        index=True,
        help="Checksum of the content of the attachment, kept by the system.",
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
            ("void", "Void"),
        ],
        required=True,
        default="draft",
        readonly=True,
        copy=False,
        help=(
            "Draft: waiting for verification. Verified: the document has been "
            "checked. Void: the file was entered by mistake and is ignored."
        ),
    )
    date_start = fields.Date(
        string="Valid From",
        help="First day the document applies. Empty: no lower limit.",
    )
    date_end = fields.Date(
        string="Valid Until",
        help="Last day the document applies. Empty: no upper limit.",
    )
    verified_by_id = fields.Many2one(
        string="Verified By",
        comodel_name="res.users",
        readonly=True,
        copy=False,
        ondelete="restrict",
        help="User who verified the document.",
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
        help=(
            "The uploader verified the document because no other verifier "
            "was available."
        ),
    )
    retire_reason = fields.Text(
        string="Retire Reason",
        readonly=True,
        copy=False,
        help="Why the document stops applying.",
    )
    retired_by_id = fields.Many2one(
        string="Retired By",
        comodel_name="res.users",
        readonly=True,
        copy=False,
        ondelete="restrict",
        help="User who retired the document.",
    )
    retired_date = fields.Datetime(
        string="Retired On",
        readonly=True,
        copy=False,
        help="Date and time the document was retired.",
    )
    void_reason = fields.Text(
        string="Void Reason",
        readonly=True,
        copy=False,
        help="Why the file is void.",
    )
    voided_by_id = fields.Many2one(
        string="Voided By",
        comodel_name="res.users",
        readonly=True,
        copy=False,
        ondelete="restrict",
        help="User who voided the file.",
    )
    voided_date = fields.Datetime(
        string="Voided On",
        readonly=True,
        copy=False,
        help="Date and time the file was voided.",
    )
    replaces_id = fields.Many2one(
        string="Replaces",
        comodel_name="client_permanent_file.item",
        readonly=True,
        copy=False,
        index=True,
        ondelete="restrict",
        help="Previous version of the document that this file replaces.",
    )
    end_before_replace = fields.Date(
        string="Previous End Date",
        readonly=True,
        copy=False,
        help=(
            "Last validity day the replaced file had before the replacement. "
            "It is restored when this file is voided."
        ),
    )

    @api.model_create_multi
    def create(self, vals_list):
        """Create draft files and take ownership of their attachments.

        The state and the action fields cannot be set on creation.  The
        attachment is linked to the new file so that its access follows the
        access to the file, and its checksum is stored.

        :param list vals_list: values of the files to create
        :return: the created files
        :rtype: recordset
        :raises UserError: if a file is not created as a plain draft
        """
        for vals in vals_list:
            if not vals.get("name") and vals.get("attachment_id"):
                attachment = self.env["ir.attachment"].browse(vals["attachment_id"])
                vals["name"] = attachment.name
        records = super().create(vals_list)
        if not records._is_system_write():
            records._check_created_values()
        records._bind_attachment()
        records._sync_checksum()
        return records

    def write(self, vals):
        """Refuse direct changes of the fields managed by the actions.

        :param dict vals: values to write
        :return: result of the parent ``write``
        :rtype: bool
        :raises UserError: if a locked or protected field would change
        """
        if not self._is_system_write():
            self._check_direct_write(vals)
        result = super().write(vals)
        if "attachment_id" in vals:
            self._bind_attachment()
            self._sync_checksum()
        return result

    def unlink(self):
        """Refuse every deletion: a wrong file is voided instead.

        :raises UserError: always, when there is a file to delete
        """
        if self:
            self._raise_user_error(
                _("Delete a Permanent File"),
                _("Permanent File documents cannot be deleted"),
                _("Void the file instead"),
            )
        return super().unlink()

    @api.constrains("file_id", "checksum", "date_start", "date_end")
    def _check_duplicate_file(self):
        """Refuse the same content twice over overlapping periods.

        Void files are ignored.  An empty date is unbounded and the limits
        are included.  The check is skipped while repositories are merged,
        because no file may be lost then.

        :raises ValidationError: if another file of the repository has the
            same content over an overlapping period
        """
        if self.env.context.get(MERGE_CONTEXT_KEY) is SYSTEM_TOKEN:
            return
        for record in self.sudo():
            if record.state == "void" or not record.checksum:
                continue
            criteria = [
                ("id", "!=", record.id),
                ("file_id", "=", record.file_id.id),
                ("checksum", "=", record.checksum),
                ("state", "!=", "void"),
            ]
            if record.date_start:
                criteria += [
                    "|",
                    ("date_end", "=", False),
                    ("date_end", ">=", record.date_start),
                ]
            if record.date_end:
                criteria += [
                    "|",
                    ("date_start", "=", False),
                    ("date_start", "<=", record.date_end),
                ]
            duplicate = self.sudo().search(criteria, limit=1)
            if duplicate:
                error_message = (
                    _(
                        """
Context: Save a Permanent File document
Database ID: %s
Problem: The same file already applies over this period (%s)
Solution: Use the existing file or choose a period that does not overlap
"""
                    )
                    % (record.id, duplicate.name)
                )
                raise ValidationError(error_message)

    @api.constrains("date_start", "date_end")
    def _check_date_range(self):
        """Require the end date not to precede the start date.

        :raises ValidationError: if ``date_end`` is before ``date_start``
        """
        for record in self.sudo():
            if (
                record.date_start
                and record.date_end
                and record.date_end < record.date_start
            ):
                error_message = (
                    _(
                        """
Context: Save a Permanent File document
Database ID: %s
Problem: Valid Until is before Valid From
Solution: Set Valid Until on or after Valid From
"""
                    )
                    % (record.id,)
                )
                raise ValidationError(error_message)

    def action_verify(self):
        """Verify draft files.

        The uploader may verify the own file only when the repository has no
        other allowed verifier.
        """
        for record in self:
            record._check_action_access()
            record.sudo()._verify()

    def action_retire(self, reason, date_end):
        """Stop applying verified files after a given day.

        :param str reason: why the document stops applying
        :param date_end: last day the document applies
        """
        for record in self:
            record._check_action_access()
            record.sudo()._retire(reason, date_end)

    def action_unretire(self):
        """Cancel the retirement of files: they apply without end date."""
        for record in self:
            record._check_action_access()
            record.sudo()._unretire()

    def action_replace(self, attachment_id, date_start, name=None):
        """Replace a verified file by a newer version.

        :param int attachment_id: attachment of the new version
        :param date_start: first day the new version applies
        :param str name: name of the new version, the attachment name if empty
        :return: the new draft file
        :rtype: recordset
        """
        self.ensure_one()
        self._check_action_access()
        attachment = self.env["ir.attachment"].browse(attachment_id).exists()
        if attachment:
            # The new file is created as superuser: check the caller here.
            attachment.check("read")
        record = self.sudo()._replace(attachment, date_start, name)
        return self.browse(record.id)

    def action_void(self, reason):
        """Void files entered by mistake.

        Voiding a replacement gives its validity back to the replaced file,
        or connects the next version to it.

        :param str reason: why the file is void
        """
        for record in self:
            record._check_action_access()
            record.sudo()._void(reason)

    def _verify(self):
        """Set a draft file to verified and record who did it.

        :raises UserError: if the file is not a draft, or the uploader tries
            to verify it although another verifier exists
        """
        self.ensure_one()
        context = _("Verify a Permanent File document")
        if self.state != "draft":
            self._raise_user_error(
                context,
                _("Only a draft file can be verified"),
                _("Select a draft file"),
            )
        user = self.env.user
        self_verified = self.create_uid == user
        if self_verified and self.file_id._get_allowed_verifiers() - user:
            self._raise_user_error(
                context,
                _("You uploaded this file and another verifier is available"),
                _("Ask another verifier to verify the file"),
            )
        self._bind_attachment()
        self._system_write(
            {
                "state": "verified",
                "verified_by_id": user.id,
                "verified_date": fields.Datetime.now(),
                "self_verified": self_verified,
            }
        )

    def _retire(self, reason, date_end):
        """Set the end date of a verified file and record why.

        :param str reason: why the document stops applying
        :param date_end: last day the document applies
        :raises UserError: if the file is not verified, the reason or date is
            missing, or the date precedes the start date
        """
        self.ensure_one()
        context = _("Retire a Permanent File document")
        date_end = fields.Date.to_date(date_end)
        if self.state != "verified":
            self._raise_user_error(
                context,
                _("Only a verified file can be retired"),
                _("Verify the file first, or void it"),
            )
        self._check_reason(context, reason)
        if not date_end:
            self._raise_user_error(
                context,
                _("The last validity day is missing"),
                _("Fill in Valid Until"),
            )
        if self.date_start and date_end < self.date_start:
            self._raise_user_error(
                context,
                _("Valid Until is before Valid From"),
                _("Set Valid Until on or after Valid From"),
            )
        self._system_write(
            {
                "date_end": date_end,
                "retire_reason": reason,
                "retired_by_id": self.env.user.id,
                "retired_date": fields.Datetime.now(),
            }
        )

    def _unretire(self):
        """Clear the end date and the retirement data of a retired file.

        :raises UserError: if the file is not a retired verified file, or a
            newer version replaces it
        """
        self.ensure_one()
        context = _("Cancel the retirement of a Permanent File document")
        if self.state != "verified" or not self.retired_date:
            self._raise_user_error(
                context,
                _("The file is not a retired verified file"),
                _("Select a retired file"),
            )
        if self._get_successor():
            self._raise_user_error(
                context,
                _("A newer version replaces this file"),
                _("Void the newer version first"),
            )
        self._system_write(
            {
                "date_end": False,
                "retire_reason": False,
                "retired_by_id": False,
                "retired_date": False,
            }
        )

    def _replace(self, attachment, date_start, name):
        """End a verified file and create the draft of its newer version.

        The replaced file ends the day before the new version starts.  Its
        former end date is kept on the new version.

        :param attachment: ``ir.attachment`` record of the new version
        :param date_start: first day the new version applies
        :param str name: name of the new version, may be empty
        :return: the new draft file
        :rtype: recordset
        :raises UserError: if the file cannot be replaced or the data of the
            new version is missing or invalid
        """
        self.ensure_one()
        context = _("Replace a Permanent File document")
        date_start = fields.Date.to_date(date_start)
        if self.state != "verified":
            self._raise_user_error(
                context,
                _("Only a verified file can be replaced"),
                _("Verify the file first, or void it"),
            )
        if self._get_successor():
            self._raise_user_error(
                context,
                _("A newer version already replaces this file"),
                _("Replace the newer version instead"),
            )
        if not attachment or not date_start:
            self._raise_user_error(
                context,
                _("The new attachment or its first validity day is missing"),
                _("Provide both the attachment and Valid From"),
            )
        if self.date_start and date_start <= self.date_start:
            self._raise_user_error(
                context,
                _("The new version must start after the replaced file"),
                _("Choose a later Valid From"),
            )
        end_before_replace = self.date_end
        self._system_write({"date_end": date_start - timedelta(days=1)})
        return self.with_context(**{SYSTEM_CONTEXT_KEY: SYSTEM_TOKEN}).create(
            {
                "file_id": self.file_id.id,
                "attachment_id": attachment.id,
                "name": name or attachment.name,
                "date_start": date_start,
                "replaces_id": self.id,
                "end_before_replace": end_before_replace,
            }
        )

    def _void(self, reason):
        """Void a file and repair the chain of versions.

        When the voided file replaces another one, the next version, if any,
        is connected to the replaced file, which then ends the day before
        it; an earlier end date set by hand is kept.  Without a next version
        the replaced file gets its former end date back, but only if its end
        date is still the one set by the replacement.

        :param str reason: why the file is void
        :raises UserError: if the file is already void or the reason is
            missing
        """
        self.ensure_one()
        context = _("Void a Permanent File document")
        if self.state == "void":
            self._raise_user_error(
                context,
                _("The file is already void"),
                _("Select a file that is not void"),
            )
        self._check_reason(context, reason)
        previous = self.replaces_id
        paired = bool(
            previous
            and self.date_start
            and previous.date_end == self.date_start - timedelta(days=1)
        )
        successor = self._get_successor()
        self._system_write(
            {
                "state": "void",
                "void_reason": reason,
                "voided_by_id": self.env.user.id,
                "voided_date": fields.Datetime.now(),
            }
        )
        if not previous or previous.state == "void":
            return
        if successor:
            last_day = successor.date_start - timedelta(days=1)
            successor._system_write(
                {
                    "replaces_id": previous.id,
                    "end_before_replace": self.end_before_replace,
                }
            )
            ended_earlier = previous.date_end and previous.date_end < last_day
            if paired or not ended_earlier:
                previous._system_write({"date_end": last_day})
        elif paired:
            previous._system_write({"date_end": self.end_before_replace})

    def _get_successor(self):
        """Return the version that currently replaces this file.

        :return: the non-void file replacing this one, may be empty
        :rtype: recordset
        """
        self.ensure_one()
        return self.sudo().search(
            [("replaces_id", "=", self.id), ("state", "!=", "void")], limit=1
        )

    def _check_action_access(self):
        """Require read access to the file and the role of verifier.

        The superuser is not restricted.

        :raises AccessError: if the user cannot read the file or is not a
            verifier of the repository
        """
        self.ensure_one()
        if self.env.su:
            return
        self.check_access_rights("read")
        self.check_access_rule("read")
        if not self.file_id.sudo()._is_verifier(self.env.user):
            error_message = (
                _(
                    """
Context: Run an action on a Permanent File document
Database ID: %s
Problem: You are neither a validator nor a reviewer of this client
Solution: Ask a validator or the reviewer of the engagement
"""
                )
                % (self.id,)
            )
            raise AccessError(error_message)

    def _check_reason(self, context, reason):
        """Require a non-blank reason.

        :param str context: operation shown in the error message
        :param str reason: reason given by the user
        :raises UserError: if the reason is empty
        """
        if not reason or not reason.strip():
            self._raise_user_error(
                context,
                _("The reason is missing"),
                _("Fill in the reason"),
            )

    def _raise_user_error(self, context, problem, solution):
        """Raise a structured ``UserError`` about these files.

        :param str context: operation the user was doing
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
                context,
                ", ".join(str(item_id) for item_id in self.ids),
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

    def _check_direct_write(self, vals):
        """Refuse a direct change of protected or locked fields.

        :param dict vals: values the caller wants to write
        :raises UserError: if one of the fields may not be changed
        """
        keys = set(vals)
        context = _("Edit a Permanent File document")
        if keys & _PROTECTED_FIELDS:
            self._raise_user_error(
                context,
                _("These fields are managed by the system: %s")
                % ", ".join(sorted(keys & _PROTECTED_FIELDS)),
                _("Use the Verify, Retire, Replace or Void action"),
            )
        if keys & _VERIFIED_LOCKED_FIELDS and self.filtered(
            lambda record: record.state == "verified"
        ):
            self._raise_user_error(
                context,
                _("The file, its name and Valid From are locked once verified"),
                _("Replace or void the file"),
            )
        if "date_end" in keys and self.filtered(lambda record: record.state != "draft"):
            self._raise_user_error(
                context,
                _("Valid Until of this file only changes through an action"),
                _("Use the Retire or Replace action"),
            )
        if "date_start" in keys and self.filtered("replaces_id"):
            self._raise_user_error(
                context,
                _("Valid From of a replacement is set by the Replace action"),
                _("Void the replacement and replace the file again"),
            )

    def _check_created_values(self):
        """Require new files to be plain drafts.

        :raises UserError: if a state or an action field was given
        """
        for record in self.sudo():
            filled = [name for name in _ACTION_FIELDS if record[name]]
            if record.state != "draft" or filled:
                record._raise_user_error(
                    _("Create a Permanent File document"),
                    _("A new file must be a draft without action data"),
                    _("Create the draft, then use the actions"),
                )

    def _bind_attachment(self):
        """Link the attachment of every file to the file itself.

        Only an attachment that is not linked to another record can be used,
        and the caller must be allowed to read it.

        :raises UserError: if the attachment is linked to another record
        """
        for record in self:
            record.attachment_id.check("read")
            attachment = record.attachment_id.sudo()
            linked_here = (
                attachment.res_model == self._name and attachment.res_id == record.id
            )
            if linked_here and not attachment.res_field:
                continue
            if attachment.res_id or attachment.res_field:
                record._raise_user_error(
                    _("Attach a document to a Permanent File"),
                    _("The attachment already belongs to another record"),
                    _("Upload the document again"),
                )
            attachment.write({"res_model": self._name, "res_id": record.id})

    def _sync_checksum(self):
        """Store on every file the checksum of its attachment."""
        for record in self.sudo():
            checksum = record.attachment_id.checksum
            if record.checksum != checksum:
                record._system_write({"checksum": checksum})

    @api.model
    def _get_locked_item_domain(self, attachment_ids):
        """Return the domain of the files that lock the given attachments.

        Extension point: override to lock the attachments of more files.

        :param list attachment_ids: ids of ``ir.attachment`` records
        :return: search domain on this model
        :rtype: list
        """
        return [
            ("attachment_id", "in", attachment_ids),
            ("state", "=", "verified"),
        ]

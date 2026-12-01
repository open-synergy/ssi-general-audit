# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import format_date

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
    "end_before_retire",
    "void_reason",
    "voided_by_id",
    "voided_date",
    "replaces_id",
    "end_before_replace",
)
# Fields that a direct write can never change.
_PROTECTED_FIELDS = set(_ACTION_FIELDS) | {
    "state",
    "file_id",
    "checksum",
    "snapshot_line_ids",
}
# Fields locked once a file is verified.
_VERIFIED_LOCKED_FIELDS = {"attachment_id", "name", "date_start"}


class ClientPermanentFileItem(models.Model):
    """File of a Permanent File repository.

    One attached document with its validity period (``date_start`` to
    ``date_end``, both included, empty meaning unbounded).  A file is created
    in draft, verified once, and ends its life by being retired, replaced by
    a newer version or voided.  Files are never deleted.

    Anyone who may upload documents to the repository may verify them, the own
    uploads included; retiring, replacing and voiding need a validator, the
    responsible user or a reviewer.  The state, the verifier and the action dates change only
    through the action methods; the attachment of a verified file, or of a file kept in
    the archive of a confirmed worksheet, cannot be deleted or overwritten.

    Users who may read such a worksheet may read its archived files, even
    when they may not open the repository.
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
        help="The user who verified the document also uploaded it.",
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
    end_before_retire = fields.Date(
        string="Valid Until Before Retirement",
        readonly=True,
        copy=False,
        help=(
            "Last validity day the document had before it was retired. "
            "Cancel Retirement restores it."
        ),
    )
    end_before_replace = fields.Date(
        string="Previous End Date",
        readonly=True,
        copy=False,
        help=(
            "Last validity day of the replaced file before the replacement, or "
            "the one set by retiring it afterwards. Voiding this file never "
            "extends the replaced file beyond this day. "
            "It is restored when this file is voided."
        ),
    )

    snapshot_line_ids = fields.Many2many(
        string="Archived In",
        comodel_name="general_audit_ws_f5a3cee.permanent",
        relation="rel_ga_f5a3cee_permanent_2_snapshot_item",
        column1="item_id",
        column2="f5a3cee_permanent_id",
        readonly=True,
        copy=False,
        help="Worksheet lines that keep this file in their archive.",
    )

    @api.depends_context("uid")
    @api.depends("snapshot_line_ids")
    def _compute_snapshot_reader_ids(self):
        """Add the current user when the user may read an archive of the file.

        The value depends on the current user: it only tells whether that
        user may read a worksheet that keeps the file.
        """
        user = self.env["res.users"].browse(self.env.uid)
        worksheets = self.sudo().mapped("snapshot_line_ids.worksheet_id")
        readable = self._get_readable_worksheets(user, worksheets)
        for record in self:
            result = self.env["res.users"]
            if record.sudo().snapshot_line_ids.worksheet_id & readable:
                result = user
            record.snapshot_reader_ids = result

    def _search_snapshot_reader_ids(self, operator, value):
        """Search the files archived in a worksheet some users may read.

        :param str operator: ``=`` or ``in``
        :param value: user id, or list of user ids
        :return: search domain on this model
        :rtype: list
        :raises UserError: if the operator is not supported
        """
        if operator not in ("=", "in"):
            self._raise_user_error(
                _("Search the readers of archived documents"),
                _("Operator %s is not supported") % operator,
                _("Use = or in"),
            )
        user_ids = value if isinstance(value, (list, tuple)) else [value]
        lines = (
            self.env["general_audit_ws_f5a3cee.permanent"]
            .sudo()
            .search([("snapshot_item_ids", "!=", False)])
        )
        worksheets = lines.mapped("worksheet_id")
        readable = self.env["general_audit_ws_f5a3cee"]
        for user in self.env["res.users"].browse([uid for uid in user_ids if uid]):
            readable |= self._get_readable_worksheets(user, worksheets)
        return [("snapshot_line_ids.worksheet_id", "in", readable.ids)]

    snapshot_reader_ids = fields.Many2many(
        string="Archive Readers",
        comodel_name="res.users",
        compute="_compute_snapshot_reader_ids",
        search="_search_snapshot_reader_ids",
        help="Technical field used to grant read access to archived files.",
    )

    @api.depends_context("uid")
    @api.depends("file_id")
    def _compute_action_access_ok(self):
        """Tell whether the current user may run the actions on the file."""
        for record in self:
            result = True
            try:
                record._check_action_access()
            except AccessError:
                result = False
            record.action_access_ok = result

    action_access_ok = fields.Boolean(
        string="Can Run Actions",
        compute="_compute_action_access_ok",
        help="The current user may retire, replace and void this document.",
    )

    @api.depends_context("uid")
    @api.depends("file_id")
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
        help="The current user may verify this document.",
    )

    @api.model
    def _get_readable_worksheets(self, user, worksheets):
        """Return the worksheets a user may read.

        :param user: ``res.users`` record
        :param worksheets: ``general_audit_ws_f5a3cee`` records
        :return: the readable ones, as superuser
        :rtype: recordset
        """
        Worksheet = self.env["general_audit_ws_f5a3cee"].with_user(user)
        if not worksheets or not Worksheet.check_access_rights(
            "read", raise_exception=False
        ):
            return worksheets.sudo().browse()
        found = Worksheet.search([("id", "in", worksheets.ids)])
        return worksheets.sudo().browse(found.ids)

    def name_get(self):
        """Mark void files in their display name.

        :return: list of ``(id, display name)`` pairs
        :rtype: list
        """
        return [
            (
                record.id,
                _("%s (Void)") % record.name if record.state == "void" else record.name,
            )
            for record in self
        ]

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
            self.check_access_rights("write")
            self.check_access_rule("write")
            self._check_direct_write(vals)
            self._check_change_access()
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
            # Only the record rules: no group may delete, yet the users of the
            # repository get the explanation below instead of an access error.
            self.check_access_rule("unlink")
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
        because no file may be lost then, and while a file is retired.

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

        Anyone who may upload documents to the repository may verify them,
        the own uploads included.
        """
        for record in self:
            record._check_verify_access()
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
        """Cancel the retirement of files.

        Each file gets back the last validity day it had before it was
        retired.
        """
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

    def action_open_retire_wizard(self):
        """Ask for the reason and last validity day, then retire the file.

        :return: window action opening the wizard
        :rtype: dict
        """
        return self._open_action_wizard("retire", _("Retire Document"))

    def action_open_replace_wizard(self):
        """Ask for the new version of the document, then replace the file.

        :return: window action opening the wizard
        :rtype: dict
        """
        return self._open_action_wizard("replace", _("Replace Document"))

    def action_open_void_wizard(self):
        """Ask for the reason, then void the file.

        :return: window action opening the wizard
        :rtype: dict
        """
        return self._open_action_wizard("void", _("Void Document"))

    def _open_action_wizard(self, action, title):
        """Open the wizard that runs an action needing more data.

        :param str action: ``retire``, ``replace`` or ``void``
        :param str title: title of the dialog
        :return: window action opening the wizard
        :rtype: dict
        """
        self.ensure_one()
        return {
            "name": title,
            "type": "ir.actions.act_window",
            "res_model": "client_permanent_file_item_action",
            "view_mode": "form",
            "views": [(False, "form")],
            "target": "new",
            "context": {"default_item_id": self.id, "default_action": action},
        }

    def _verify(self):
        """Set a draft file to verified and record who did it.

        :raises UserError: if the file is not a draft
        """
        self.ensure_one()
        operation = _("Verify a Permanent File document")
        if self.state != "draft":
            self._raise_user_error(
                operation,
                _("Only a draft file can be verified"),
                _("Select a draft file"),
            )
        user = self.env.user
        self_verified = self.create_uid == user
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

        When a newer version replaces the file, the day is also kept on that
        version, so that voiding it never extends the file beyond it.

        :param str reason: why the document stops applying
        :param date_end: last day the document applies
        :raises UserError: if the file is not verified, the reason or date is
            missing, the date precedes the start date, it is after the current
            end date, or it reaches the first day of the newer version
        """
        self.ensure_one()
        operation = _("Retire a Permanent File document")
        date_end = fields.Date.to_date(date_end)
        if self.state != "verified":
            self._raise_user_error(
                operation,
                _("Only a verified file can be retired"),
                _("Verify the file first, or void it"),
            )
        self._check_reason(operation, reason)
        if not date_end:
            self._raise_user_error(
                operation,
                _("The last validity day is missing"),
                _("Fill in Valid Until"),
            )
        if self.date_start and date_end < self.date_start:
            self._raise_user_error(
                operation,
                _("Valid Until is before Valid From"),
                _("Set Valid Until on or after Valid From"),
            )
        successor = self._get_successor()
        end_before_retire = self.end_before_retire
        if not self.retired_date:
            # A replaced file was already shortened: keep the day it had
            # before that, which applies again once the newer version is void.
            end_before_retire = (
                successor.end_before_replace if successor else self.date_end
            )
        if successor.date_start and date_end >= successor.date_start:
            self._raise_user_error(
                operation,
                _("Valid Until reaches the newer version, which starts on %s")
                % format_date(self.env, successor.date_start),
                _("Set Valid Until before that day"),
            )
        if self.date_end and date_end > self.date_end:
            self._raise_user_error(
                operation,
                _("Valid Until is after the current one, %s")
                % format_date(self.env, self.date_end),
                _(
                    "Choose that day or an earlier one. Retiring never extends a "
                    "document"
                ),
            )
        # Retiring only shortens the period, so it adds no overlap; duplicates
        # left by a merge of clients must stay retirable.
        self.with_context(**{MERGE_CONTEXT_KEY: SYSTEM_TOKEN})._system_write(
            {
                "date_end": date_end,
                "retire_reason": reason,
                "retired_by_id": self.env.user.id,
                "retired_date": fields.Datetime.now(),
                "end_before_retire": end_before_retire,
            }
        )
        if successor:
            successor._system_write({"end_before_replace": date_end})

    def _unretire(self):
        """Restore the end date and clear the retirement data of a file.

        :raises UserError: if the file is not a retired verified file, or a
            newer version replaces it
        """
        self.ensure_one()
        operation = _("Cancel the retirement of a Permanent File document")
        if self.state != "verified" or not self.retired_date:
            self._raise_user_error(
                operation,
                _("The file is not a retired verified file"),
                _("Select a retired file"),
            )
        if self._get_successor():
            self._raise_user_error(
                operation,
                _("A newer version replaces this file"),
                _("Void the newer version first"),
            )
        self._system_write(
            {
                "date_end": self.end_before_retire,
                "end_before_retire": False,
                "retire_reason": False,
                "retired_by_id": False,
                "retired_date": False,
            }
        )

    def _replace(self, attachment, date_start, name):
        """End a verified file and create the draft of its newer version.

        The replaced file ends the day before the new version starts, or
        keeps its end date when that one is earlier.  Replacing never extends
        a file and never changes its retirement data.  Its former end date
        is kept on the new version.

        :param attachment: ``ir.attachment`` record of the new version
        :param date_start: first day the new version applies
        :param str name: name of the new version, may be empty
        :return: the new draft file
        :rtype: recordset
        :raises UserError: if the file cannot be replaced or the data of the
            new version is missing or invalid
        """
        self.ensure_one()
        operation = _("Replace a Permanent File document")
        date_start = fields.Date.to_date(date_start)
        if self.state != "verified":
            self._raise_user_error(
                operation,
                _("Only a verified file can be replaced"),
                _("Verify the file first, or void it"),
            )
        if self._get_successor():
            self._raise_user_error(
                operation,
                _("A newer version already replaces this file"),
                _("Replace the newer version instead"),
            )
        if not attachment or not date_start:
            self._raise_user_error(
                operation,
                _("The new attachment or its first validity day is missing"),
                _("Provide both the attachment and Valid From"),
            )
        if self.date_start and date_start <= self.date_start:
            self._raise_user_error(
                operation,
                _("The new version must start after the replaced file"),
                _("Choose a later Valid From"),
            )
        end_before_replace = self.date_end
        last_day = self._get_earliest_end(
            end_before_replace, date_start - timedelta(days=1)
        )
        if last_day != end_before_replace:
            self._system_write({"date_end": last_day})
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
        it, or on its former end date when that one is earlier; an earlier
        end date set by hand is kept.  Without a next version the replaced
        file gets its former end date back, but only if its end date is
        still the one set by the replacement.  The former end date follows a
        retirement made after the replacement, so a retired file is never
        extended beyond the day set by Retire.

        :param str reason: why the file is void
        :raises UserError: if the file is already void or the reason is
            missing
        """
        self.ensure_one()
        operation = _("Void a Permanent File document")
        if self.state == "void":
            self._raise_user_error(
                operation,
                _("The file is already void"),
                _("Select a file that is not void"),
            )
        self._check_reason(operation, reason)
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
            if paired:
                previous._system_write(
                    {
                        "date_end": self._get_earliest_end(
                            self.end_before_replace, last_day
                        )
                    }
                )
            elif not ended_earlier:
                previous._system_write({"date_end": last_day})
        elif paired:
            previous._system_write({"date_end": self.end_before_replace})

    @api.model
    def _get_earliest_end(self, date_end, last_day):
        """Return the earlier of an end date and a last validity day.

        :param date_end: end date of a file, empty for no upper limit
        :param last_day: last validity day required by a newer version
        :return: ``date_end`` when it is set and earlier, else ``last_day``
        :rtype: datetime.date
        """
        if date_end and date_end < last_day:
            return date_end
        return last_day

    def _get_successor(self):
        """Return the version that currently replaces this file.

        :return: the non-void file replacing this one, may be empty
        :rtype: recordset
        """
        self.ensure_one()
        return self.sudo().search(
            [("replaces_id", "=", self.id), ("state", "!=", "void")], limit=1
        )

    def _check_change_access(self):
        """Allow changes of a document to its uploader and to verifiers.

        The superuser is not restricted.

        :raises AccessError: if the user neither uploaded a document nor is a
            validator or reviewer of the repository
        """
        if self.env.su:
            return
        for record in self:
            if record.sudo().create_uid == self.env.user:
                continue
            if not record.file_id.sudo()._is_verifier(self.env.user):
                error_message = (
                    _(
                        """
Context: Change a Permanent File document
Database ID: %s
Problem: You did not upload this document and are neither a validator nor a \
reviewer of this client
Solution: Ask the uploader, a validator or a reviewer of the engagement
"""
                    )
                    % (record.id,)
                )
                raise AccessError(error_message)

    def _check_action_access(self):
        """Require access to the repository file and a role allowed to act.

        The superuser is not restricted.  Reading the file only through the
        archive of a worksheet is not enough.

        :raises AccessError: if the user may not change the file, or is not a
            validator, responsible user or reviewer of the repository
        """
        self.ensure_one()
        if self.env.su:
            return
        self.check_access_rights("read")
        # The write rules, because reading an archive must not allow actions.
        self.check_access_rule("write")
        if not self.file_id.sudo()._is_action_user(self.env.user):
            error_message = (
                _(
                    """
Context: Run an action on a Permanent File document
Database ID: %s
Problem: You are not a validator, the responsible user or a reviewer of this client
Solution: Ask a validator, the responsible user or the reviewer of the engagement
"""
                )
                % (self.id,)
            )
            raise AccessError(error_message)

    def _check_verify_access(self):
        """Require access to the repository file and the right to verify it.

        A user may verify when the record rules let the user change the file
        and the user may upload documents or is a verifier of the repository.
        The superuser is not restricted.

        :raises AccessError: if the user may not change the file, or may
            neither upload documents nor is a verifier of the repository
        """
        self.ensure_one()
        if self.env.su:
            return
        self.check_access_rights("read")
        # The write rules, because reading an archive must not allow actions.
        self.check_access_rule("write")
        if self.check_access_rights("create", raise_exception=False):
            return
        if not self.file_id.sudo()._is_verifier(self.env.user):
            error_message = (
                _(
                    """
Context: Verify a Permanent File document
Database ID: %s
Problem: You may not upload documents of this client
Solution: Ask a user of the engagement who may upload documents
"""
                )
                % (self.id,)
            )
            raise AccessError(error_message)

    def _check_reason(self, operation, reason):
        """Require a non-blank reason.

        :param str operation: operation shown in the error message
        :param str reason: reason given by the user
        :raises UserError: if the reason is empty
        """
        if not reason or not reason.strip():
            self._raise_user_error(
                operation,
                _("The reason is missing"),
                _("Fill in the reason"),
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
        operation = _("Edit a Permanent File document")
        if keys & _PROTECTED_FIELDS:
            self._raise_user_error(
                operation,
                _("These fields are managed by the system: %s")
                % ", ".join(sorted(keys & _PROTECTED_FIELDS)),
                _("Use the Verify, Retire, Replace or Void action"),
            )
        if keys & _VERIFIED_LOCKED_FIELDS and self.filtered(
            lambda record: record.state == "verified"
        ):
            self._raise_user_error(
                operation,
                _("The file, its name and Valid From are locked once verified"),
                _("Replace or void the file"),
            )
        if "attachment_id" in keys and self.sudo().filtered("snapshot_line_ids"):
            self._raise_user_error(
                operation,
                _("The file of an archived document is locked"),
                _("Void the document and upload the new file"),
            )
        if "date_end" in keys and self.filtered(lambda record: record.state != "draft"):
            self._raise_user_error(
                operation,
                _("Valid Until of this file only changes through an action"),
                _("Use the Retire or Replace action"),
            )
        if "date_start" in keys and self.filtered("replaces_id"):
            self._raise_user_error(
                operation,
                _("Valid From of a replacement is set by the Replace action"),
                _("Void the replacement and replace the file again"),
            )

    def _check_created_values(self):
        """Require new files to be plain drafts.

        :raises UserError: if a state or an action field was given
        """
        for record in self.sudo():
            fields_to_check = _ACTION_FIELDS + ("snapshot_line_ids",)
            filled = [name for name in fields_to_check if record[name]]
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
            "|",
            ("state", "=", "verified"),
            ("snapshot_line_ids", "!=", False),
        ]

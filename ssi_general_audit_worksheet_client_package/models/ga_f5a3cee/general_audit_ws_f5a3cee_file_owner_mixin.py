# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

import pytz

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from ..client_permanent_file_item import SYSTEM_CONTEXT_KEY, SYSTEM_TOKEN

# Context default that would fill the legacy attachments of a new line.
_LEGACY_DEFAULT = "default_attachment_ids"


def get_verification_date(files):
    """Return the day of the latest verification of a list of files.

    The day is the one in the time zone of the user who verified that file,
    UTC when the user has none.

    :param files: records with ``verified_date`` and ``verified_by_id``, all
        of them with a verification date
    :return: the day
    :rtype: date
    """
    latest = max(files, key=lambda item: item.verified_date)
    timezone = pytz.timezone(latest.verified_by_id.tz or "UTC")
    moment = pytz.utc.localize(latest.verified_date)
    return moment.astimezone(timezone).date()


class GeneralAuditWsF5a3ceeFileOwnerMixin(models.AbstractModel):
    """Line of the Data Collection worksheet (f5a3cee) with verified files.

    Common part of the Primary, Current File and data lines.  The documents
    of a line are held in ``file_ids``, one record per document, each
    verified on its own.  ``complete_ok`` follows the verification when the
    line has files, and is set by the user when it has none.  ``date`` is
    the day of the latest verification: it is filled when a file is verified
    or its verification is cancelled, and can only be changed by hand while
    the line has no file.  ``attachment_ids`` only keeps the links made
    before the files existed.

    A concrete model defines ``date``, ``attachment_ids`` and ``file_ids``,
    and sets
    ``_file_inverse_name`` to the field of the file that points to it.
    """

    _name = "general_audit_ws_f5a3cee.file_owner_mixin"
    _description = "Data Collection (f5a3cee) - File Owner Mixin"
    _file_inverse_name = None

    @api.depends("file_ids")
    def _compute_has_file(self):
        """Tell whether the line has at least one file."""
        for record in self:
            result = bool(record.sudo().file_ids)
            record.has_file = result

    has_file = fields.Boolean(
        string="Has Files",
        compute="_compute_has_file",
        help="The line has files, so Completed follows their verification.",
    )

    @api.depends("file_ids", "file_ids.state")
    def _compute_complete_ok(self):
        """Complete a line with files when all of them are verified.

        A line without files keeps the value set by the user.
        """
        for record in self:
            files = record.sudo().file_ids
            if files:
                result = all(item.state == "verified" for item in files)
            else:
                result = record.complete_ok
            record.complete_ok = result

    complete_ok = fields.Boolean(
        string="Completed",
        compute="_compute_complete_ok",
        store=True,
        readonly=False,
        default=False,
        help=(
            "Set automatically when the line has files: checked once all of "
            "them are verified. A line without files is marked by hand."
        ),
    )

    @api.model_create_multi
    def create(self, vals_list):
        """Create lines, refusing legacy attachments and forced values.

        :param list vals_list: values of the lines to create
        :return: the created lines
        :rtype: recordset
        :raises UserError: if attachments are given, or completion or date
            is given together with files
        """
        if self._is_system_write():
            return super().create(vals_list)
        context = {
            key: value
            for key, value in self.env.context.items()
            if key != _LEGACY_DEFAULT
        }
        self = self.with_context(context)
        vals_list = [dict(vals) for vals in vals_list]
        for vals in vals_list:
            if "attachment_ids" in vals:
                if self._is_linked_change(vals.pop("attachment_ids"), []):
                    self._raise_legacy_attachment_error()
        records = super().create(vals_list)
        for record, vals in zip(records, vals_list):
            if vals.get("complete_ok") and record.sudo().file_ids:
                record._raise_manual_completion_error()
            if vals.get("date") and record.sudo().file_ids:
                record._raise_manual_date_error()
        return records

    def write(self, vals):
        """Refuse legacy attachments and manual values of filed lines.

        :param dict vals: values to write
        :return: result of the parent ``write``
        :rtype: bool
        :raises UserError: if the legacy attachments would change, or the
            completion or date of a line with files would change
        """
        if not self._is_system_write():
            if "attachment_ids" in vals:
                vals = dict(vals)
                value = vals.pop("attachment_ids")
                for record in self:
                    current_ids = record.sudo().attachment_ids.ids
                    if self._is_linked_change(value, current_ids):
                        record._raise_legacy_attachment_error()
            if "complete_ok" in vals:
                value = bool(vals["complete_ok"])
                for record in self:
                    if record.sudo().file_ids and value != record.complete_ok:
                        record._raise_manual_completion_error()
            if "date" in vals:
                value = fields.Date.to_date(vals["date"]) or False
                for record in self:
                    if record.sudo().file_ids and value != record.date:
                        record._raise_manual_date_error()
        return super().write(vals)

    def unlink(self):
        """Refuse to delete a line that has a verified file.

        :return: result of the parent ``unlink``
        :rtype: bool
        :raises UserError: if one of the lines has a verified file
        """
        self.check_access_rights("unlink")
        self.check_access_rule("unlink")
        files = self.sudo().mapped("file_ids")
        files._check_no_verified_file()
        attachments = files.mapped("attachment_id")
        result = super().unlink()
        # The files went with their line in the database, without their unlink.
        self.env["general_audit_ws_f5a3cee.line_file"]._remove_unused_attachments(
            attachments
        )
        return result

    def _is_linked_change(self, value, current_ids):
        """Tell whether a value would change a list of linked records.

        :param value: x2many commands, or a plain value
        :param list current_ids: ids linked at the moment
        :return: ``True`` if the linked records would differ
        :rtype: bool
        """
        if not isinstance(value, (list, tuple)):
            return bool(value)
        current = set(current_ids)
        result = set(current)
        for command in value:
            if command[0] in (0, 1):
                return True
            if command[0] in (2, 3):
                result.discard(command[1])
            elif command[0] == 4:
                result.add(command[1])
            elif command[0] == 5:
                result = set()
            elif command[0] == 6:
                result = set(command[2])
        return result != current

    def _raise_legacy_attachment_error(self):
        """Refuse a change of the legacy attachments.

        :raises UserError: always
        """
        error_message = (
            _(
                """
Context: Save a Data Collection line
Database ID: %s
Problem: Files are no longer attached to the line directly
Solution: Use Upload Attachment to add files to the line
"""
            )
            % (", ".join(str(line_id) for line_id in self.ids),)
        )
        raise UserError(error_message)

    def _raise_manual_completion_error(self):
        """Refuse to set the completion of a line with files by hand.

        :raises UserError: always
        """
        error_message = (
            _(
                """
Context: Mark a Data Collection line as completed
Database ID: %s
Problem: Completed of a line with files follows their verification
Solution: Verify the files of the line, or cancel their verification
"""
            )
            % (", ".join(str(line_id) for line_id in self.ids),)
        )
        raise UserError(error_message)

    def _raise_manual_date_error(self):
        """Refuse to set the date of a line with files by hand.

        :raises UserError: always
        """
        error_message = (
            _(
                """
Context: Change the date of a Data Collection line
Database ID: %s
Problem: The date of a line with files follows their verification
Solution: Verify the files of the line, or cancel their verification
"""
            )
            % (", ".join(str(line_id) for line_id in self.ids),)
        )
        raise UserError(error_message)

    def _refresh_date_from_files(self):
        """Set the date of lines from the files that are verified.

        The date is the day of the latest verification, and empty when no
        file is verified.  It is kept when the verified files carry no
        verification date.
        """
        for record in self.sudo():
            verified = record.file_ids.filtered(lambda item: item.state == "verified")
            dated = verified.filtered("verified_date")
            if dated:
                value = get_verification_date(dated)
            elif not verified:
                value = False
            else:
                continue
            record.with_context(**{SYSTEM_CONTEXT_KEY: SYSTEM_TOKEN}).write(
                {"date": value}
            )

    def _is_system_write(self):
        """Tell whether the current write comes from this module itself.

        :return: ``True`` if the context holds the private token
        :rtype: bool
        """
        return self.env.context.get(SYSTEM_CONTEXT_KEY) is SYSTEM_TOKEN

    def _reset_completion_without_file(self):
        """Mark the lines that lost their last file as not completed."""
        lines = self.sudo().exists().filtered(lambda line: not line.file_ids)
        if lines:
            lines.with_context(**{SYSTEM_CONTEXT_KEY: SYSTEM_TOKEN}).write(
                {"complete_ok": False}
            )

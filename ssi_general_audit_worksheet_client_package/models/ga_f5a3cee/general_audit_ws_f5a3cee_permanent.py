# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from ..client_permanent_file_item import SYSTEM_CONTEXT_KEY, SYSTEM_TOKEN
from .general_audit_ws_f5a3cee_file_owner_mixin import get_verification_date

# Fields only the module itself may set on a line.
_SYSTEM_FIELDS = (
    "permanent_file_id",
    "snapshot_item_ids",
    "snapshot_taken",
    "snapshot_complete_ok",
    "date_follows_files",
)
# Fields that can no longer change once the files of a line are kept.
_SNAPSHOT_LOCKED_FIELDS = ("worksheet_id", "data_collection_id")
# Context defaults that would fill the files or the completion of a new line.
_REPOSITORY_DEFAULTS = ("default_attachment_ids", "default_complete_ok")


class GeneralAuditWsF5a3ceePermanent(models.Model):
    """Permanent File line of the Data Collection worksheet (f5a3cee).

    Tracks one requested item of type Permanent File.  Rows are populated from
    the Data Collection master items of that type, or added by the user.
    Every row requires such a master item.

    A line is linked to the repository of the client for its master item
    (``permanent_file_id``).  It does not hold files itself: it shows the
    files of the repository that apply over the audit period (``item_ids``),
    and ``complete_ok`` follows their verification.  When the worksheet is
    confirmed the list and the completion are kept as a snapshot, so the
    archive does not change afterwards.  Files and completion cannot be
    changed on the line.  ``attachment_ids`` only keeps the files attached
    before the repository existed.

    ``date`` is the day of the latest verification among the verified files
    that apply, also on lines created after the verification.  It follows the
    repository until the worksheet is confirmed, and can only be changed by
    hand while the line has no file.

    Populate never deletes a line that is completed, has attachments or has
    files.
    """

    _name = "general_audit_ws_f5a3cee.permanent"
    _inherit = [
        "general_audit_ws_f5a3cee.file_line_mixin",
        "general_audit_ws_f5a3cee.line_guard_mixin",
    ]
    _description = "Data Collection (f5a3cee) - Permanent File"
    _worksheet_field = "permanent_ids"

    data_collection_id = fields.Many2one(
        required=True,
        domain="[('type', '=', 'permanent_file')]",
        help="Data Collection master item (type Permanent File) of this line.",
    )
    attachment_ids = fields.Many2many(
        string="Attachments",
        comodel_name="ir.attachment",
        relation="rel_ga_f5a3cee_permanent_2_attachment",
        column1="f5a3cee_permanent_id",
        column2="attachment_id",
        domain="[('res_model', '=', 'general_audit_ws_f5a3cee'), "
        "('res_id', '=', worksheet_id)]",
        help=(
            "Files attached to the line before the Permanent File repository "
            "existed. New files are uploaded to the repository."
        ),
    )
    permanent_file_id = fields.Many2one(
        string="Permanent File Repository",
        comodel_name="client_permanent_file",
        readonly=True,
        copy=False,
        index=True,
        ondelete="restrict",
        help=(
            "Repository of the client for the Data Collection item of this "
            "line, kept by the system."
        ),
    )

    @api.depends_context("uid")
    @api.depends(
        "permanent_file_id",
        "snapshot_taken",
        "snapshot_item_ids",
        "permanent_file_id.item_ids",
        "permanent_file_id.item_ids.state",
        "permanent_file_id.item_ids.date_start",
        "permanent_file_id.item_ids.date_end",
        "worksheet_id.date_start",
        "worksheet_id.date_end",
    )
    def _compute_item_ids(self):
        """List the files of the line that the current user may read."""
        Item = self.env["client_permanent_file.item"]
        for record in self:
            result = Item.browse()
            items = record._get_line_items()
            if items:
                result = Item.search([("id", "in", items.ids)])
            record.item_ids = result

    item_ids = fields.Many2many(
        string="Files",
        comodel_name="client_permanent_file.item",
        compute="_compute_item_ids",
        help=(
            "Files of the repository that apply over the audit period. After "
            "the worksheet is confirmed: the files kept at that moment."
        ),
    )
    snapshot_item_ids = fields.Many2many(
        string="Archived Files",
        comodel_name="client_permanent_file.item",
        relation="rel_ga_f5a3cee_permanent_2_snapshot_item",
        column1="f5a3cee_permanent_id",
        column2="item_id",
        readonly=True,
        copy=False,
        help="Files kept when the worksheet was confirmed.",
    )
    snapshot_taken = fields.Boolean(
        string="Files Archived",
        readonly=True,
        copy=False,
        help="The files and the completion of this line are frozen.",
    )
    snapshot_complete_ok = fields.Boolean(
        string="Archived Completion",
        readonly=True,
        copy=False,
        help="Value of Completed kept when the worksheet was confirmed.",
    )

    @api.depends(
        "permanent_file_id",
        "snapshot_taken",
        "snapshot_item_ids",
        "permanent_file_id.item_ids",
        "permanent_file_id.item_ids.state",
        "permanent_file_id.item_ids.date_start",
        "permanent_file_id.item_ids.date_end",
        "worksheet_id.date_start",
        "worksheet_id.date_end",
    )
    def _compute_has_file(self):
        """Tell whether the line shows at least one file."""
        for record in self:
            result = bool(record._get_line_items())
            record.has_file = result

    has_file = fields.Boolean(
        string="Has Files",
        compute="_compute_has_file",
        help="The line has files, so Date follows their verification.",
    )

    @api.depends(
        "permanent_file_id",
        "snapshot_taken",
        "permanent_file_id.item_ids",
        "permanent_file_id.item_ids.state",
        "permanent_file_id.item_ids.date_start",
        "permanent_file_id.item_ids.date_end",
        "permanent_file_id.item_ids.verified_date",
        "permanent_file_id.item_ids.verified_by_id",
        "worksheet_id.date_start",
        "worksheet_id.date_end",
    )
    def _compute_date(self):
        """Date a line with the latest verification of its applicable files.

        The date is emptied when the line loses its last verified file.  It
        is kept when the line has a snapshot, has no repository, never had a
        verified file, or its verified files carry no verification date.
        """
        # Read every stored value before the first one is assigned.
        stored = [(line, line.date, line.date_follows_files) for line in self]
        for record, value, follows in stored:
            if record.permanent_file_id and not record.snapshot_taken:
                verified = record._get_applicable_items().filtered(
                    lambda item: item.state == "verified"
                )
                dated = verified.filtered("verified_date")
                if dated:
                    value = get_verification_date(dated)
                elif follows and not verified:
                    value = False
                follows = bool(verified)
            record.date = value
            record.date_follows_files = follows

    date = fields.Date(
        compute="_compute_date",
        store=True,
        readonly=False,
        help=(
            "Day of the latest verification of the files that apply, locked "
            "while the line has files. Entered by hand otherwise."
        ),
    )
    date_follows_files = fields.Boolean(
        string="Date Follows Files",
        compute="_compute_date",
        store=True,
        copy=False,
        help="The date comes from a verified file of the repository.",
    )

    @api.depends(
        "permanent_file_id",
        "snapshot_taken",
        "snapshot_complete_ok",
        "permanent_file_id.item_ids",
        "permanent_file_id.item_ids.state",
        "permanent_file_id.item_ids.date_start",
        "permanent_file_id.item_ids.date_end",
        "worksheet_id.date_start",
        "worksheet_id.date_end",
    )
    def _compute_complete_ok(self):
        """Complete a line when all its repository files are verified.

        A line with a snapshot keeps the archived value.  A line without a
        repository, whose master item changed type before it was linked,
        keeps its stored value.
        """
        for record in self:
            if record.snapshot_taken:
                result = record.snapshot_complete_ok
            elif record.permanent_file_id:
                result = record._are_items_verified(record._get_applicable_items())
            else:
                result = record.complete_ok
            record.complete_ok = result

    complete_ok = fields.Boolean(
        compute="_compute_complete_ok",
        store=True,
        readonly=True,
        default=None,
        help=(
            "Set automatically when the line has at least one applicable file "
            "and all of them are verified."
        ),
    )

    @api.model_create_multi
    def create(self, vals_list):
        """Create lines and link them to the repository of the client.

        :param list vals_list: values of the lines to create
        :return: the created lines
        :rtype: recordset
        :raises UserError: if the master item is missing, or a field managed
            by the system, files or completion are given
        """
        if not self._is_system_write():
            context = {
                key: value
                for key, value in self.env.context.items()
                if key not in _REPOSITORY_DEFAULTS
            }
            self = self.with_context(context)
            vals_list = [self._check_create_values(vals) for vals in vals_list]
        records = super().create(vals_list)
        records._sync_permanent_file()
        return records

    def write(self, vals):
        """Refuse direct changes of the files and completion of the lines.

        :param dict vals: values to write
        :return: result of the parent ``write``
        :rtype: bool
        :raises UserError: if a field managed by the system, the files or the
            completion would change, or the master item would be emptied
        """
        if not self._is_system_write():
            vals = self._check_write_values(vals)
        result = super().write(vals)
        if "data_collection_id" in vals or "worksheet_id" in vals:
            self._sync_permanent_file()
        return result

    @api.constrains("data_collection_id")
    def _check_data_collection_type(self):
        """Require a master item of type Permanent File.

        :raises ValidationError: if the master item has another type
        """
        for record in self.sudo():
            if record.data_collection_id.type != "permanent_file":
                error_message = (
                    _(
                        """
Context: Save a Permanent File line
Database ID: %s
Problem: The Data Collection item is not of type Permanent File
Solution: Choose a Data Collection item of type Permanent File
"""
                    )
                    % (record.id,)
                )
                raise ValidationError(error_message)

    def _filter_removable(self):
        """Keep the lines that already hold work of the user.

        :return: the lines that are neither completed nor have attachments
            or files
        :rtype: recordset
        """
        return (
            super()
            ._filter_removable()
            .filtered(
                lambda line: not line.complete_ok
                and not line.attachment_ids
                and not line._get_line_items()
            )
        )

    def _get_applicable_items(self):
        """Return the files of the repository valid for the audit period.

        Void files are ignored.  A file applies when its validity period
        overlaps the audit period of the worksheet, limits included; an
        empty date is unbounded.

        :return: ``client_permanent_file.item`` records, as superuser
        :rtype: recordset
        """
        self.ensure_one()
        record = self.sudo()
        date_start = record.worksheet_id.date_start
        date_end = record.worksheet_id.date_end
        return record.permanent_file_id.item_ids.filtered(
            lambda item: item.state != "void"
            and (not item.date_start or not date_end or item.date_start <= date_end)
            and (not item.date_end or not date_start or item.date_end >= date_start)
        )

    def _get_line_items(self):
        """Return the files the line shows.

        :return: the archived files if the line has a snapshot, else the
            applicable files, as superuser
        :rtype: recordset
        """
        self.ensure_one()
        record = self.sudo()
        if record.snapshot_taken:
            return record.snapshot_item_ids
        return record._get_applicable_items()

    def _are_items_verified(self, items):
        """Tell whether a list of files completes a line.

        :param items: ``client_permanent_file.item`` records
        :return: ``True`` if there is a file and all of them are verified
        :rtype: bool
        """
        return bool(items) and all(item.state == "verified" for item in items)

    def _sync_permanent_file(self):
        """Link every line to the repository of its client and master item.

        Lines with a snapshot are not touched.  A line whose master item is no
        longer of type Permanent File keeps the repository of that item, if it
        has one.
        """
        Repository = self.env["client_permanent_file"].sudo()
        for record in self.sudo():
            if record.snapshot_taken:
                continue
            master = record.data_collection_id
            audit = record.worksheet_id.general_audit_id
            repository = Repository.browse()
            if master.type == "permanent_file" and audit.partner_id:
                repository = Repository._get_or_create(
                    audit.partner_id, master, audit.company_id
                )
            elif (
                record.permanent_file_id.data_collection_id == master
                and record.permanent_file_id.partner_id == audit.partner_id
            ):
                repository = record.permanent_file_id
            if record.permanent_file_id != repository:
                record._system_write({"permanent_file_id": repository.id})

    def _take_snapshot(self, verified_only=False):
        """Keep the applicable files and the completion of repository lines.

        :param bool verified_only: leave draft files out of the kept list; the
            completion still considers every applicable file
        """
        # A date still to be computed must follow the files before the
        # snapshot freezes it.
        self.sudo().mapped("date")
        for record in self.sudo().filtered("permanent_file_id"):
            items = record._get_applicable_items()
            kept = items
            if verified_only:
                kept = items.filtered(lambda item: item.state == "verified")
            record._system_write(
                {
                    "snapshot_item_ids": [(6, 0, kept.ids)],
                    "snapshot_taken": True,
                    "snapshot_complete_ok": record._are_items_verified(items),
                }
            )

    def _clear_snapshot(self):
        """Drop the snapshot so the lines follow the repository again.

        The repository is synchronised afterwards, because the client of the
        audit may have changed meanwhile.
        """
        records = self.sudo().filtered("snapshot_taken")
        if not records:
            return
        records._system_write(
            {
                "snapshot_item_ids": [(5, 0, 0)],
                "snapshot_taken": False,
                "snapshot_complete_ok": False,
            }
        )
        records._sync_permanent_file()

    def _check_create_values(self, vals):
        """Check the values of a new line given by a user.

        Empty values that the web client sends for every field are accepted.
        The fields managed by the system are always set empty, so that
        defaults taken from the context cannot fill them.

        :param dict vals: values of the new line
        :return: the values to create the line with
        :rtype: dict
        :raises UserError: if the master item is missing, or a field managed
            by the system, files or completion have a value
        """
        vals = dict(vals)
        operation = _("Create a Permanent File line")
        for name in _SYSTEM_FIELDS:
            if self._is_x2many_change(vals.get(name), []):
                self._raise_system_field_error(operation, name)
            vals[name] = False
        vals["snapshot_item_ids"] = [(5, 0, 0)]
        default_master = self.env.context.get("default_data_collection_id")
        if not vals.get("data_collection_id", default_master):
            self._raise_master_required_error(operation)
        if "attachment_ids" in vals:
            if self._is_x2many_change(vals.pop("attachment_ids"), []):
                self._raise_repository_field_error(operation, "attachment_ids")
        if "complete_ok" in vals and vals.pop("complete_ok"):
            self._raise_repository_field_error(operation, "complete_ok")
        return vals

    def _check_write_values(self, vals):
        """Check a change of lines made by a user.

        :param dict vals: values the user wants to write
        :return: the values without the ones that change nothing
        :rtype: dict
        :raises UserError: if a field managed by the system, the files, the
            completion or the date of a line with files would change, or the
            master item would be emptied
        """
        operation = _("Edit a Permanent File line")
        for name in _SYSTEM_FIELDS:
            if name in vals:
                self._raise_system_field_error(operation, name)
        if any(name in vals for name in _SNAPSHOT_LOCKED_FIELDS):
            self._check_snapshot_locked(vals)
        if "data_collection_id" in vals and not vals["data_collection_id"]:
            self._raise_master_required_error(operation)
        if "date" in vals:
            value = fields.Date.to_date(vals["date"]) or False
            for line in self:
                if line.sudo()._get_line_items() and value != line.date:
                    line._raise_user_error(
                        operation,
                        _("The date of a line with files follows their verification"),
                        _(
                            "Upload and verify the files in the Permanent File "
                            "repository"
                        ),
                    )
        if "attachment_ids" not in vals and "complete_ok" not in vals:
            return vals
        vals = dict(vals)
        master_changes = "data_collection_id" in vals
        if "attachment_ids" in vals:
            value = vals.pop("attachment_ids")
            for line in self:
                current_ids = line.sudo().attachment_ids.ids
                if self._is_x2many_change(value, current_ids):
                    self._raise_repository_field_error(operation, "attachment_ids")
        if "complete_ok" in vals:
            value = bool(vals.pop("complete_ok"))
            for line in self:
                old = False if master_changes else line.complete_ok
                if value != old:
                    self._raise_repository_field_error(operation, "complete_ok")
        return vals

    def _check_snapshot_locked(self, vals):
        """Refuse to move or re-point a line that has a snapshot.

        :param dict vals: values the user wants to write
        :raises UserError: if the worksheet or master item of an archived
            line would change
        """
        for record in self.sudo().filtered("snapshot_taken"):
            for name in _SNAPSHOT_LOCKED_FIELDS:
                if name in vals and vals[name] != record[name].id:
                    record._raise_user_error(
                        _("Edit a Permanent File line"),
                        _("The files of this line are archived"),
                        _("Restart the Data Collection before changing the line"),
                    )

    def _is_x2many_change(self, value, current_ids):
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

    def _raise_system_field_error(self, operation, name):
        """Refuse a change of a field managed by the system.

        :param str operation: operation the user was doing
        :param str name: name of the field
        :raises UserError: always
        """
        self._raise_user_error(
            operation,
            _("These fields are managed by the system: %s") % name,
            _("Leave the field unchanged"),
        )

    def _raise_master_required_error(self, operation):
        """Refuse a line without Data Collection item.

        :param str operation: operation the user was doing
        :raises UserError: always
        """
        self._raise_user_error(
            operation,
            _("A Data Collection item is required"),
            _("Choose a Data Collection item of type Permanent File"),
        )

    def _raise_repository_field_error(self, operation, name):
        """Refuse a change of a value that comes from the repository.

        :param str operation: operation the user was doing
        :param str name: name of the field
        :raises UserError: always
        """
        self._raise_user_error(
            operation,
            _("A Permanent File line takes %s from the repository") % name,
            _("Upload and verify the files in the Permanent File repository"),
        )

    def _raise_user_error(self, operation, problem, solution):
        """Raise a structured ``UserError`` about these lines.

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
                ", ".join(str(line_id) for line_id in self.ids),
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
        """Write fields that only the module itself may change.

        :param dict vals: values to write
        :return: result of ``write``
        :rtype: bool
        """
        return (
            self.sudo().with_context(**{SYSTEM_CONTEXT_KEY: SYSTEM_TOKEN}).write(vals)
        )

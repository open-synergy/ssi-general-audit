# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from ..client_permanent_file_item import SYSTEM_CONTEXT_KEY, SYSTEM_TOKEN

# Fields only the module itself may set on a line.
_SYSTEM_FIELDS = (
    "permanent_file_id",
    "snapshot_item_ids",
    "snapshot_taken",
    "snapshot_complete_ok",
)
# Fields that can no longer change once the files of a line are kept.
_SNAPSHOT_LOCKED_FIELDS = ("worksheet_id", "data_collection_id")


class GeneralAuditWsF5a3ceePermanent(models.Model):
    """Permanent File line of the Data Collection worksheet (f5a3cee).

    Tracks one requested item of type Permanent File.  Rows are populated from
    the Data Collection master items of that type, or added by the user
    without a master item.

    A line with a master item of type Permanent File is linked to the
    repository of the client (``permanent_file_id``).  It does not hold files
    itself: it shows the files of the repository that apply over the audit
    period (``item_ids``), and ``complete_ok`` follows their verification.
    When the worksheet is confirmed the list and the completion are kept as a
    snapshot, so the archive does not change afterwards.  A line without a
    master item keeps its own attachments and its manual completion.

    Populate never deletes a line that is completed, has attachments or has
    files.
    """

    _name = "general_audit_ws_f5a3cee.permanent"
    _inherit = ["general_audit_ws_f5a3cee.file_line_mixin"]
    _description = "Data Collection (f5a3cee) - Permanent File"
    _worksheet_field = "permanent_ids"

    data_collection_id = fields.Many2one(
        domain="[('type', '=', 'permanent_file')]",
        help="Data Collection master item (type Permanent File) of this line, if any.",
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
            "Files attached as supporting evidence of a line without a "
            "master item. Only attachments linked to this worksheet can be "
            "selected."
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
        "snapshot_complete_ok",
        "permanent_file_id.item_ids",
        "permanent_file_id.item_ids.state",
        "permanent_file_id.item_ids.date_start",
        "permanent_file_id.item_ids.date_end",
        "worksheet_id.date_start",
        "worksheet_id.date_end",
    )
    def _compute_complete_ok(self):
        """Complete a repository line when all its files are verified.

        A line with a snapshot keeps the archived value.  A line without a
        repository keeps the value set by the user.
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
        readonly=False,
        default=None,
        help=(
            "Line with a master item: set automatically when it has at least "
            "one applicable file and all of them are verified. Line without a "
            "master item: mark it once the item has been received and "
            "reviewed."
        ),
    )

    @api.depends_context("uid")
    @api.depends("permanent_file_id")
    def _compute_permanent_file_access_ok(self):
        """Tell whether the current user may open the repository."""
        Repository = self.env["client_permanent_file"]
        for record in self:
            repository = record.sudo().permanent_file_id
            result = False
            if repository:
                result = bool(Repository.search_count([("id", "=", repository.id)]))
            record.permanent_file_access_ok = result

    permanent_file_access_ok = fields.Boolean(
        string="Can Open Repository",
        compute="_compute_permanent_file_access_ok",
        help="The current user may open the repository of this line.",
    )

    @api.model_create_multi
    def create(self, vals_list):
        """Create lines and link them to the repository of the client.

        :param list vals_list: values of the lines to create
        :return: the created lines
        :rtype: recordset
        :raises UserError: if a field managed by the system is given, or
            files or completion are given for a line with a master item
        """
        if not self._is_system_write():
            vals_list = [self._check_create_values(vals) for vals in vals_list]
        records = super().create(vals_list)
        records._sync_permanent_file()
        return records

    def write(self, vals):
        """Refuse direct changes of the files of a line with a master item.

        :param dict vals: values to write
        :return: result of the parent ``write``
        :rtype: bool
        :raises UserError: if a field managed by the system would change
        """
        if not self._is_system_write():
            vals = self._check_write_values(vals)
        result = super().write(vals)
        if "data_collection_id" in vals or "worksheet_id" in vals:
            self._sync_permanent_file()
        return result

    def action_open_permanent_file(self):
        """Open the repository of the client for this line.

        :return: window action showing the repository
        :rtype: dict
        :raises UserError: if the line has no repository
        """
        self.ensure_one()
        repository = self.sudo().permanent_file_id
        if not repository:
            self._raise_user_error(
                _("Open the Permanent File repository"),
                _("The line has no repository"),
                _("Choose a Data Collection item of type Permanent File"),
            )
        return {
            "name": _("Permanent File"),
            "type": "ir.actions.act_window",
            "res_model": "client_permanent_file",
            "res_id": repository.id,
            "view_mode": "form",
            "views": [(False, "form")],
            "target": "current",
        }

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

        Lines with a snapshot are not touched.  A line without a master item
        has no repository.  A line whose master item is no longer of type
        Permanent File keeps the repository of that item, if it has one.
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
                master
                and record.permanent_file_id.data_collection_id == master
                and record.permanent_file_id.partner_id == audit.partner_id
            ):
                repository = record.permanent_file_id
            if record.permanent_file_id != repository:
                record._system_write({"permanent_file_id": repository.id})

    def _take_snapshot(self):
        """Keep the applicable files and the completion of repository lines."""
        for record in self.sudo().filtered("permanent_file_id"):
            items = record._get_applicable_items()
            record._system_write(
                {
                    "snapshot_item_ids": [(6, 0, items.ids)],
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
        :raises UserError: if a field managed by the system has a value
        """
        vals = dict(vals)
        context = _("Create a Permanent File line")
        for name in _SYSTEM_FIELDS:
            if self._is_x2many_change(vals.get(name), []):
                self._raise_system_field_error(context, name)
            vals[name] = False
        vals["snapshot_item_ids"] = [(5, 0, 0)]
        master = self.env["general_audit_data_collection"].browse(
            vals.get("data_collection_id")
        )
        if master.sudo().type != "permanent_file":
            return vals
        if "attachment_ids" in vals:
            if self._is_x2many_change(vals.pop("attachment_ids"), []):
                self._raise_repository_field_error(context, "attachment_ids")
        if "complete_ok" in vals and vals.pop("complete_ok"):
            self._raise_repository_field_error(context, "complete_ok")
        return vals

    def _check_write_values(self, vals):
        """Check a change of lines made by a user.

        :param dict vals: values the user wants to write
        :return: the values without the ones that change nothing
        :rtype: dict
        :raises UserError: if a field managed by the system would change
        """
        context = _("Edit a Permanent File line")
        for name in _SYSTEM_FIELDS:
            if name in vals:
                self._raise_system_field_error(context, name)
        if any(name in vals for name in _SNAPSHOT_LOCKED_FIELDS):
            self._check_snapshot_locked(vals)
        if "attachment_ids" not in vals and "complete_ok" not in vals:
            return vals
        repository_lines = self.filtered(lambda line: line._uses_repository(vals))
        if not repository_lines:
            return vals
        vals = dict(vals)
        master_changes = "data_collection_id" in vals
        if "attachment_ids" in vals:
            for line in repository_lines:
                current_ids = line.sudo().attachment_ids.ids
                if self._is_x2many_change(vals["attachment_ids"], current_ids):
                    self._raise_repository_field_error(context, "attachment_ids")
        if "complete_ok" in vals:
            for line in repository_lines:
                old = False if master_changes else line.complete_ok
                if bool(vals["complete_ok"]) != old:
                    self._raise_repository_field_error(context, "complete_ok")
        if repository_lines == self:
            vals.pop("attachment_ids", None)
            vals.pop("complete_ok", None)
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
                        _("Restart the worksheet before changing the line"),
                    )

    def _uses_repository(self, vals):
        """Tell whether the line is a repository line after a change.

        :param dict vals: values the user wants to write
        :return: ``True`` if its files and completion come from the
            repository
        :rtype: bool
        """
        self.ensure_one()
        record = self.sudo()
        if record.snapshot_taken:
            return True
        if "data_collection_id" not in vals:
            return bool(record.permanent_file_id)
        master = self.env["general_audit_data_collection"].browse(
            vals["data_collection_id"]
        )
        return master.sudo().type == "permanent_file"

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

    def _raise_system_field_error(self, context, name):
        """Refuse a change of a field managed by the system.

        :param str context: operation the user was doing
        :param str name: name of the field
        :raises UserError: always
        """
        self._raise_user_error(
            context,
            _("These fields are managed by the system: %s") % name,
            _("Leave the field unchanged"),
        )

    def _raise_repository_field_error(self, context, name):
        """Refuse a change of a value that comes from the repository.

        :param str context: operation the user was doing
        :param str name: name of the field
        :raises UserError: always
        """
        self._raise_user_error(
            context,
            _("A line with a master item takes %s from the repository") % name,
            _("Upload and verify the files in the Permanent File repository"),
        )

    def _raise_user_error(self, context, problem, solution):
        """Raise a structured ``UserError`` about these lines.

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

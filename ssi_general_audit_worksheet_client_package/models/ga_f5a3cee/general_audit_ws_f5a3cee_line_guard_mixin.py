# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError


class GeneralAuditWsF5a3ceeLineGuardMixin(models.AbstractModel):
    """Protect the lines of the Data Collection worksheet (f5a3cee).

    Users add, change and delete a line only while its worksheet is On
    Progress, and never move it to another worksheet or detail.  Who may do
    it is decided by the record rules of each line model.  Changes made by
    the system as superuser, such as keeping the archive, are not
    restricted.

    A concrete model sets ``_parent_field`` to the field that points to its
    parent.  The model must have ``worksheet_id``.
    """

    _name = "general_audit_ws_f5a3cee.line_guard_mixin"
    _description = "Data Collection (f5a3cee) - Line Guard Mixin"
    _parent_field = "worksheet_id"

    @api.model_create_multi
    def create(self, vals_list):
        """Create lines on worksheets that are On Progress.

        :param list vals_list: values of the lines to create
        :return: the created lines
        :rtype: recordset
        :raises UserError: if a worksheet is not On Progress
        """
        records = super().create(vals_list)
        if not self.env.su:
            records._check_lines_editable(_("Add a Data Collection line"))
        return records

    @api.depends_context("uid")
    def _compute_line_edit_ok(self):
        """Tell whether the current user may change the line."""
        for record in self:
            parent = record[record._parent_field]
            parent = parent._origin or parent
            result = True
            if parent:
                try:
                    parent.check_access_rights("write")
                    parent.check_access_rule("write")
                except AccessError:
                    result = False
            record.line_edit_ok = result

    line_edit_ok = fields.Boolean(
        string="Can Edit Line",
        compute="_compute_line_edit_ok",
        help="The current user may change this line.",
    )

    def write(self, vals):
        """Change lines of worksheets that are On Progress.

        :param dict vals: values to write
        :return: result of the parent ``write``
        :rtype: bool
        :raises UserError: if a worksheet is not On Progress or a line would
            be moved
        """
        if not self.env.su:
            self.check_access_rights("write")
            self.check_access_rule("write")
            operation = _("Edit a Data Collection line")
            self._check_lines_editable(operation)
            self._check_lines_not_moved(operation, vals)
        return super().write(vals)

    def unlink(self):
        """Delete lines of worksheets that are On Progress.

        :return: result of the parent ``unlink``
        :rtype: bool
        :raises UserError: if a worksheet is not On Progress
        """
        if not self.env.su:
            self.check_access_rights("unlink")
            self.check_access_rule("unlink")
            self._check_lines_editable(_("Delete a Data Collection line"))
        return super().unlink()

    def _check_lines_editable(self, operation):
        """Require the worksheet of every line to be On Progress.

        :param str operation: operation shown in the error message
        :raises UserError: if a worksheet is not in state ``open``
        """
        for record in self.sudo():
            if record.worksheet_id.state != "open":
                record._raise_line_guard_error(
                    operation,
                    _("The Data Collection is not On Progress"),
                    _("Change the lines while the Data Collection is On Progress"),
                )

    def _check_lines_not_moved(self, operation, vals):
        """Refuse to move lines to another parent.

        :param str operation: operation shown in the error message
        :param dict vals: values the user wants to write
        :raises UserError: if the parent of a line would change
        """
        name = self._parent_field
        if name not in vals:
            return
        for record in self.sudo():
            if vals[name] != record[name].id:
                record._raise_line_guard_error(
                    operation,
                    _("A line cannot be moved"),
                    _("Add a new line instead"),
                )

    def _raise_line_guard_error(self, operation, problem, solution):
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

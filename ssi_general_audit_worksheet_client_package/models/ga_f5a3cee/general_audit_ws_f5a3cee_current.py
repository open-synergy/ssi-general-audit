# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class GeneralAuditWsF5a3ceeCurrent(models.Model):
    """Current File line of the Data Collection worksheet (f5a3cee).

    Tracks one requested item of type Current File.  Rows are populated from
    the Data Collection master items of that type, or added by the user
    without a master item.  Its documents are held in ``file_ids`` and
    verified one by one; Populate never deletes a line that has files.
    """

    _name = "general_audit_ws_f5a3cee.current"
    _inherit = [
        "general_audit_ws_f5a3cee.file_owner_mixin",
        "general_audit_ws_f5a3cee.file_line_mixin",
        "general_audit_ws_f5a3cee.line_guard_mixin",
    ]
    _description = "Data Collection (f5a3cee) - Current File"
    _worksheet_field = "current_ids"
    _file_inverse_name = "current_id"

    data_collection_id = fields.Many2one(
        domain="[('type', '=', 'current_file')]",
        help="Data Collection master item (type Current File) of this line, if any.",
    )
    attachment_ids = fields.Many2many(
        string="Attachments",
        comodel_name="ir.attachment",
        relation="rel_ga_f5a3cee_current_2_attachment",
        column1="f5a3cee_current_id",
        column2="attachment_id",
        domain="[('res_model', '=', 'general_audit_ws_f5a3cee'), "
        "('res_id', '=', worksheet_id)]",
        help=(
            "Files linked to the line before files were verified one by one. "
            "Kept as source data only."
        ),
    )
    file_ids = fields.One2many(
        string="Files",
        comodel_name="general_audit_ws_f5a3cee.line_file",
        inverse_name="current_id",
        help="Documents of the line, each verified on its own.",
    )

    @api.constrains("data_collection_id")
    def _check_data_collection_type(self):
        """Accept only a master item of type Current File, or none.

        :raises ValidationError: if the master item has another type
        """
        for record in self.sudo().filtered("data_collection_id"):
            if record.data_collection_id.type != "current_file":
                error_message = (
                    _(
                        """
Context: Save a Current File line
Database ID: %s
Problem: The Data Collection item is not of type Current File
Solution: Choose a Data Collection item of type Current File, or leave it empty
"""
                    )
                    % (record.id,)
                )
                raise ValidationError(error_message)

    def _filter_removable(self):
        """Keep the lines that are completed or have files.

        :return: the lines that are neither completed nor have files
        :rtype: recordset
        """
        return (
            super()
            ._filter_removable()
            .filtered(lambda line: not line.complete_ok and not line.sudo().file_ids)
        )

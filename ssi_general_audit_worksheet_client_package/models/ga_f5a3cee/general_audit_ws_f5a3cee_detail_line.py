# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class GeneralAuditWSf5a3ceeDetailLine(models.Model):
    """Data line under a Data Collection detail (f5a3cee).

    Tracks one requested data item for the account type of the parent detail.
    Lines created by migration have no master item.  Its documents are held
    in ``file_ids`` and verified one by one.
    """

    _name = "general_audit_ws_f5a3cee.detail_line"
    _inherit = [
        "general_audit_ws_f5a3cee.file_owner_mixin",
        "general_audit_ws_f5a3cee.attachment_mixin",
        "general_audit_ws_f5a3cee.line_guard_mixin",
    ]
    _description = "Data Collection (f5a3cee) - Detail Lines"
    _order = "data_collection_code_sort, id"
    _file_inverse_name = "detail_line_id"
    _parent_field = "detail_id"

    detail_id = fields.Many2one(
        string="# Detail",
        comodel_name="general_audit_ws_f5a3cee.detail",
        required=True,
        index=True,
        ondelete="cascade",
        help="Parent detail (account type). Deleting it removes its lines.",
    )
    worksheet_id = fields.Many2one(
        string="# Worksheet",
        related="detail_id.worksheet_id",
        help="Parent Data Collection worksheet.",
    )
    name = fields.Char(
        string="Name",
        required=True,
        help=(
            "Name of the requested data. Filled from the Data Collection "
            "item, or entered manually when there is none."
        ),
    )
    data_collection_id = fields.Many2one(
        string="Data Collection Item",
        comodel_name="general_audit_data_collection",
        domain="[('type', '=', 'account_type')]",
        required=False,
        index=True,
        ondelete="restrict",
        help="Data Collection master item that this line refers to.",
    )
    data_collection_code = fields.Char(
        string="Data Collection Code",
        related="data_collection_id.code",
        store=True,
        help="Code of the Data Collection item, used to sort the lines.",
    )
    data_collection_code_sort = fields.Char(
        string="Data Collection Code Sort Key",
        related="data_collection_id.code_sort",
        store=True,
        help="Sort key of the Data Collection item code, used to sort the lines.",
    )
    data_collection_type = fields.Selection(
        string="Data Collection Type",
        related="data_collection_id.type",
        help="Type of the Data Collection item of this line.",
    )
    category_id = fields.Many2one(
        string="Category",
        comodel_name="general_audit_data_collection_category",
        ondelete="restrict",
        help=(
            "Category of the requested data. Filled from the Data "
            "Collection item, and can be chosen manually."
        ),
    )
    date = fields.Date(
        string="Date",
        help=(
            "Day of the latest verification of the files of the line, locked "
            "while the line has files. Entered by hand otherwise."
        ),
    )
    attachment_ids = fields.Many2many(
        string="Attachments",
        comodel_name="ir.attachment",
        relation="rel_ga_f5a3cee_detail_line_2_attachment",
        column1="f5a3cee_detail_line_id",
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
        inverse_name="detail_line_id",
        help="Documents of the line, each verified on its own.",
    )
    state = fields.Selection(
        related="worksheet_id.state",
        help="State of the parent worksheet.",
    )

    @api.model_create_multi
    def create(self, vals_list):
        """Create lines, filling the name from the Data Collection item.

        :param list vals_list: values of the lines to create
        :return: the created lines
        :rtype: recordset
        """
        for vals in vals_list:
            if not vals.get("name") and vals.get("data_collection_id"):
                master = self.env["general_audit_data_collection"].browse(
                    vals["data_collection_id"]
                )
                vals["name"] = master.name
            if not vals.get("category_id") and vals.get("data_collection_id"):
                master = self.env["general_audit_data_collection"].browse(
                    vals["data_collection_id"]
                )
                vals["category_id"] = master.category_id.id
        return super().create(vals_list)

    @api.onchange("data_collection_id")
    def onchange_name(self):
        """Fill the name from the selected Data Collection item."""
        if self.data_collection_id:
            self.name = self.data_collection_id.name
            self.category_id = self.data_collection_id.category_id

    @api.model
    def _get_name_key(self, name):
        """Return the form of a name used to tell two names apart.

        :param str name: name of a line, may be empty
        :return: the name without outer spaces, in lower case
        :rtype: str
        """
        return (name or "").strip().lower()

    @api.constrains("detail_id", "data_collection_id", "name")
    def _check_duplicate(self):
        """Reject a repeated Data Collection item or name.

        A Data Collection item may be used once per worksheet, and a name
        once per detail.  The message tells for which account type it is
        already used.

        :raises ValidationError: if the Data Collection item is used by
            another line of the worksheet, or the name by another line of
            the same detail.
        """
        by_master = {}
        by_name = {}
        for record in self:
            detail = record.detail_id
            worksheet = detail.worksheet_id
            if worksheet.id not in by_master:
                by_master[worksheet.id] = {}
                for line in worksheet.detail_ids.line_ids:
                    if line.data_collection_id:
                        by_master[worksheet.id].setdefault(
                            line.data_collection_id.id, []
                        ).append(line)
            if detail.id not in by_name:
                by_name[detail.id] = {}
                for line in detail.line_ids:
                    key = self._get_name_key(line.name)
                    by_name[detail.id].setdefault(key, []).append(line)
            if record.data_collection_id:
                sharing = by_master[worksheet.id][record.data_collection_id.id]
                used = [line for line in sharing if line != record][:1]
                if used:
                    other_type = used[0].detail_id.account_client_type_id
                    raise ValidationError(
                        _(
                            "Data Collection %(code)s is already used for "
                            "account type %(account_type)s."
                        )
                        % {
                            "code": record.data_collection_id.code,
                            "account_type": other_type.name,
                        }
                    )
            name = self._get_name_key(record.name)
            sharing = by_name[detail.id].get(name, [])
            if any(line != record for line in sharing):
                raise ValidationError(
                    _(
                        'Name "%(name)s" is already used in this detail for '
                        "account type %(account_type)s."
                    )
                    % {
                        "name": record.name,
                        "account_type": detail.account_client_type_id.name,
                    }
                )

    def _fill_from_master(self):
        """Fill the empty name and category from the Data Collection item.

        Values that are already filled are never overwritten.
        """
        for record in self.filtered("data_collection_id"):
            master = record.data_collection_id
            vals = {}
            if not record.name:
                vals["name"] = master.name
            if not record.category_id:
                vals["category_id"] = master.category_id.id
            if vals:
                record.write(vals)

# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo import _, fields, models
from odoo.exceptions import UserError


class ClientPermanentFileItemAction(models.TransientModel):
    """Retire, replace or void a file of a Permanent File repository.

    Opened from the buttons of a file.  It asks for the data the chosen
    action needs and runs the action of the file, which checks that the user
    is allowed to run it.
    """

    _name = "client_permanent_file_item_action"
    _description = "Client Permanent File - File Action"

    item_id = fields.Many2one(
        string="Document",
        comodel_name="client_permanent_file.item",
        required=True,
        readonly=True,
        ondelete="cascade",
        help="File the action applies to.",
    )
    action = fields.Selection(
        string="Action",
        selection=[
            ("retire", "Retire"),
            ("replace", "Replace"),
            ("void", "Void"),
        ],
        required=True,
        readonly=True,
        help=(
            "Retire: the document stops applying. Replace: a newer version "
            "takes over. Void: the file was entered by mistake."
        ),
    )
    reason = fields.Text(
        string="Reason",
        help="Why the document is retired or void.",
    )
    date_end = fields.Date(
        string="Valid Until",
        help="Last day the retired document applies.",
    )
    date_start = fields.Date(
        string="Valid From",
        help="First day the new version applies.",
    )
    datas = fields.Binary(
        string="New File",
        attachment=False,
        help="Document of the new version.",
    )
    file_name = fields.Char(
        string="New File Name",
        help="Name of the uploaded file.",
    )
    name = fields.Char(
        string="Document Name",
        help="Name of the new version. The file name is used when empty.",
    )

    def action_submit(self):
        """Run the chosen action on the file.

        :return: action closing the wizard
        :rtype: dict
        :raises UserError: if the file of a new version is missing
        """
        self.ensure_one()
        if self.action == "retire":
            self.item_id.action_retire(self.reason, self.date_end)
        elif self.action == "void":
            self.item_id.action_void(self.reason)
        else:
            self._replace_document()
        return {"type": "ir.actions.act_window_close"}

    def _replace_document(self):
        """Attach the uploaded file and replace the document with it.

        :raises UserError: if no file was uploaded
        """
        self.ensure_one()
        if not self.datas:
            raise UserError(
                _(
                    """
Context: Replace a Permanent File document
Database ID: %s
Problem: The new file is missing
Solution: Upload the file of the new version
"""
                )
                % (self.item_id.id,)
            )
        attachment = self.env["ir.attachment"].create(
            {
                "name": self.file_name or self.name or self.item_id.name,
                "datas": self.datas,
            }
        )
        self.item_id.action_replace(attachment.id, self.date_start, self.name)

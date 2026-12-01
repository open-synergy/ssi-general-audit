# Copyright 2025 OpenSynergy Indonesia
# Copyright 2025 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).
from odoo import _, fields, models
from odoo.exceptions import UserError
from odoo.tools import html_escape

from odoo.addons.ssi_decorator import ssi_decorator


class GeneralAuditWSf5a3cee(models.Model):
    """Worksheet — Data Collection (f5a3cee).

    Tracks the receipt and completeness of client-provided data.  Details
    (``detail_ids``) are auto-populated via ``action_populate_details`` from
    the account mapping of the General Audit, one per account type, each
    holding the data lines of the matching Data Collection master items.  ``permanent_ids``
    and ``current_ids`` hold the master items of type Permanent File and
    Current File; Permanent File items are limited to those valid for the
    audit period.  Populate runs only while the worksheet is On Progress.
    ``primary_ids``
    is the Client Assistance Package, filled from the master items of type
    Primary.  Each line is marked complete once the data or supporting
    documents have been received and attached.  ``reporting_timetable_ids``
    is the manually entered reporting timetable to be followed by the entity.

    This worksheet gives the engagement team a consolidated view of outstanding
    data requests and ensures no account type is overlooked before fieldwork
    begins.

    Primary, Current File and data lines hold their documents one record per
    file, verified one by one.  Confirming is refused while one of those files
    is a draft, and neither a line nor the worksheet that holds a verified file
    can be deleted.

    Permanent File lines with a master item show the files of the repository
    of the client.  Confirming is refused while one of those files is a
    draft; it keeps the list of files and the completion of every such line.
    Rejecting or restarting the worksheet drops that archive, cancelling
    keeps it.  Cancelling a worksheet without archive keeps the verified files
    of that moment.  Confirming is refused while the worksheet has no line.

    ISA/SA references: ISA 500/SA 500 (Audit Evidence);
    ISA 315/SA 315 (Identifying and Assessing Risks).
    """

    _name = "general_audit_ws_f5a3cee"
    _description = "Data Collection (f5a3cee)"
    _inherit = [
        "general_audit_worksheet_mixin",
    ]
    _type_xml_id = (
        "ssi_general_audit_worksheet_client_package." "worksheet_type_f5a3cee"
    )
    detail_ids = fields.One2many(
        string="Details",
        comodel_name="general_audit_ws_f5a3cee.detail",
        inverse_name="worksheet_id",
        help=(
            "Detail lines automatically populated from the client's " "account mapping."
        ),
    )
    primary_ids = fields.One2many(
        string="Primary",
        comodel_name="general_audit_ws_f5a3cee.primary",
        inverse_name="worksheet_id",
        help=(
            "Client Assistance Package lines. Lines linked to a Data "
            "Collection master item of type Primary are populated; the "
            "others are entered manually by the user."
        ),
    )
    reporting_timetable_ids = fields.One2many(
        string="Reporting Timetable",
        comodel_name="general_audit_ws_f5a3cee.reporting_timetable",
        inverse_name="worksheet_id",
        help=(
            "Reporting timetable to be followed by the entity, entered "
            "manually by the user."
        ),
    )
    permanent_ids = fields.One2many(
        string="Permanent File",
        comodel_name="general_audit_ws_f5a3cee.permanent",
        inverse_name="worksheet_id",
        help=(
            "Permanent File lines. Every line has a Data Collection master "
            "item of type Permanent File. Lines are populated, and the user can "
            "add more."
        ),
    )
    current_ids = fields.One2many(
        string="Current File",
        comodel_name="general_audit_ws_f5a3cee.current",
        inverse_name="worksheet_id",
        help=(
            "Current File lines. Lines linked to a Data Collection master "
            "item of type Current File are populated; the others are entered "
            "manually by the user."
        ),
    )

    def unlink(self):
        """Refuse to delete a worksheet that holds a verified file.

        :return: result of the parent ``unlink``
        :rtype: bool
        :raises UserError: if one of the lines has a verified file
        """
        self.check_access_rights("unlink")
        self.check_access_rule("unlink")
        self.env["general_audit_ws_f5a3cee.line_file"].sudo().search(
            [("worksheet_id", "in", self.ids)]
        )._check_no_verified_file()
        return super().unlink()

    def _create_details_data(self, mapping):
        self.ensure_one()
        data = {
            "worksheet_id": self.id,
            "account_client_type_id": mapping.id,
        }
        return data

    def _update_details_data(self, mapping):
        self.ensure_one()
        data = {
            "account_client_type_id": mapping.id,
        }
        return data

    def action_populate_details(self):
        """Populate details, their data lines, file lines and Primary lines.

        Every worksheet is checked before any of them is changed.

        :raises AccessError: if the user may not change one of the
            worksheets.
        :raises UserError: if one of the worksheets is not On Progress.
        """
        self._check_populate_access()
        self._check_populate_state()
        for record in self:
            record._create_details()
            record._populate_detail_lines()
            record.permanent_ids._sync_permanent_file()
            record._populate_file_lines("permanent_file", "permanent_ids")
            record._populate_file_lines("current_file", "current_ids")
            record._populate_primary_lines()

    def _check_populate_access(self):
        """Allow Populate only to users who may change the worksheets.

        The account mapping is read with elevated rights, and the audit team
        only reads the worksheet and its lines, so the worksheet is checked
        before anything is changed.

        :raises AccessError: if the user may not change one of the worksheets.
        """
        self.check_access_rights("write")
        self.check_access_rule("write")

    def _check_populate_state(self):
        """Allow Populate only on worksheets that are On Progress.

        :raises UserError: if one of the worksheets is not in state ``open``.
        """
        for record in self:
            if record.state != "open":
                error_message = (
                    _(
                        """
Context: Populate a Data Collection
Database ID: %s
Problem: The Data Collection is not On Progress
Solution: Populate the Data Collection while its status is On Progress
"""
                    )
                    % (record.id,)
                )
                raise UserError(error_message)

    def _create_details(self):
        """Create one detail per account type mapped for the General Audit.

        A detail whose account type is no longer mapped is deleted, unless
        it holds a completed line, a line with files or a line without
        master item.

        The mapping is read with elevated rights, so Populate does not require
        access to Client Account Mapping.  Mappings of other General Audits
        are ignored.
        """
        self.ensure_one()
        Detail = self.env["general_audit_ws_f5a3cee.detail"]
        AccMapping = self.env["client_account_mapping"]

        criteria = [("general_audit_id", "=", self.general_audit_id.id)]

        acc_mapping_type_ids = (
            AccMapping.sudo().search(criteria).mapped("detail_ids").type_id.sudo(False)
        )
        mapping = {chk.account_client_type_id.id: chk for chk in self.detail_ids}

        if acc_mapping_type_ids:
            for acc_type in acc_mapping_type_ids:
                if acc_type.id not in mapping:
                    Detail.create(self._create_details_data(acc_type))
                else:
                    mapping[acc_type.id].write(self._update_details_data(acc_type))

            for chk in self.detail_ids:
                if (
                    chk.account_client_type_id.id not in acc_mapping_type_ids.ids
                    and not chk.sudo().line_ids.file_ids
                    and not chk.line_ids.filtered("complete_ok")
                    and all(line.data_collection_id for line in chk.line_ids)
                ):
                    chk.unlink()

    def _populate_detail_lines(self):
        """Sync the data lines of every detail with the master items.

        A line is kept when its master is still active, of type
        ``account_type``, of the detail's account type and valid over the
        audit period.  Lines without a master, completed lines and lines
        with files are never deleted.

        Obsolete lines of every detail are deleted before lines are added,
        so a master item can move to another account type.  A master item
        is not added when a kept line of the Data Collection already uses it, or
        when its detail already has a line with the same name.
        """
        self.ensure_one()
        Master = self.env["general_audit_data_collection"]
        Line = self.env["general_audit_ws_f5a3cee.detail_line"]
        plan = []
        for detail in self.detail_ids:
            masters = Master.search(
                self._prepare_file_master_domain("account_type")
                + [("account_type_id", "=", detail.account_client_type_id.id)]
            )
            detail.line_ids._fill_from_master()
            obsolete = detail.line_ids.filtered(
                lambda line: line.data_collection_id
                and line.data_collection_id not in masters
                and not line.complete_ok
                and not line.sudo().file_ids
            )
            obsolete.unlink()
            plan.append((detail, masters))
        used = self.detail_ids.line_ids.mapped("data_collection_id")
        vals_list = []
        skipped = []
        for detail, masters in plan:
            names = {Line._get_name_key(line.name) for line in detail.line_ids}
            for master in masters - detail.line_ids.mapped("data_collection_id"):
                key = Line._get_name_key(master.name)
                if master in used or key in names:
                    skipped.append((detail, master))
                    continue
                names.add(key)
                vals_list.append(
                    {
                        "detail_id": detail.id,
                        "data_collection_id": master.id,
                        "name": master.name,
                        "category_id": master.category_id.id,
                    }
                )
        if vals_list:
            Line.create(vals_list)
        self._post_skipped_masters(skipped)

    def _post_skipped_masters(self, skipped):
        """Record in the chatter the master items Populate did not add.

        :param list skipped: pairs of detail and master item
        """
        self.ensure_one()
        if not skipped:
            return
        entries = [
            "<li>%s: %s</li>"
            % (
                html_escape(detail.account_client_type_id.display_name),
                html_escape(master.display_name),
            )
            for detail, master in skipped
        ]
        body = "<p>%s</p><ul>%s</ul>" % (
            html_escape(
                _(
                    "Populate did not add these Data Collection items because a "
                    "line of the Data Collection already uses the item or the name:"
                )
            ),
            "".join(entries),
        )
        # A log note, so Populate does not need an email address of the user.
        self._message_log(body=body)

    def _populate_file_lines(self, item_type, field_name):
        """Sync one list of file lines with the master items of one type.

        Only the master items returned by ``_prepare_file_master_domain``
        are used.  A line of another master item is removed when its model
        allows it.  Lines without a master item are never touched.

        :param str item_type: type of the master items to use
        :param str field_name: worksheet one2many that holds the lines
        """
        self.ensure_one()
        Master = self.env["general_audit_data_collection"]
        masters = Master.search(self._prepare_file_master_domain(item_type))
        existing = self[field_name].mapped("data_collection_id")
        vals_list = [
            {
                "worksheet_id": self.id,
                "data_collection_id": master.id,
                "description": master.name,
                "category_id": master.category_id.id,
            }
            for master in masters - existing
        ]
        if vals_list:
            self[field_name].create(vals_list)
        self[field_name]._fill_from_master()
        self[field_name].filtered(
            lambda line: line.data_collection_id
            and line.data_collection_id not in masters
        )._filter_removable().unlink()

    def _prepare_file_master_domain(self, item_type):
        """Return the domain of the master items that fill a file list.

        Only the items whose validity period overlaps the audit period of
        the worksheet are returned, limits included.

        :param str item_type: type of the master items to use
        :return: search domain on ``general_audit_data_collection``
        :rtype: list
        """
        self.ensure_one()
        return [
            ("type", "=", item_type),
            "|",
            ("date_start", "=", False),
            ("date_start", "<=", self.date_end),
            "|",
            ("date_end", "=", False),
            ("date_end", ">=", self.date_start),
        ]

    def _populate_primary_lines(self):
        """Sync the Primary lines with the Primary master items.

        Only active master items of type Primary that are valid over the
        audit period are used.  Lines without a master item, completed
        lines and lines with files are never deleted.
        """
        self.ensure_one()
        Master = self.env["general_audit_data_collection"]
        Primary = self.env["general_audit_ws_f5a3cee.primary"]
        masters = Master.search(self._prepare_file_master_domain("primary"))
        existing = self.primary_ids.mapped("data_collection_id")
        vals_list = [
            {
                "worksheet_id": self.id,
                "data_collection_id": master.id,
                "description": master.name,
            }
            for master in masters - existing
        ]
        if vals_list:
            Primary.create(vals_list)
        self.primary_ids._fill_from_master()
        self.primary_ids.filtered(
            lambda line: line.data_collection_id
            and line.data_collection_id not in masters
            and not line.complete_ok
            and not line.sudo().file_ids
        ).unlink()

    @ssi_decorator.pre_confirm_check()
    def _10_check_draft_permanent_files(self):
        """Refuse to confirm while an applicable Permanent File is a draft.

        :raises UserError: naming the draft files of the Permanent File lines
        """
        self.ensure_one()
        names = []
        for line in self.sudo().permanent_ids:
            if not line.permanent_file_id or line.snapshot_taken:
                continue
            drafts = line._get_applicable_items().filtered(
                lambda item: item.state == "draft"
            )
            names += ["- %s: %s" % (line.description, item.name) for item in drafts]
        if names:
            error_message = (
                _(
                    """
Context: Confirm a Data Collection
Database ID: %s
Problem: These Permanent File documents are not verified yet:
%s
Solution: Verify or void the documents, then confirm the Data Collection
"""
                )
                % (self.id, "\n".join(names))
            )
            raise UserError(error_message)

    @ssi_decorator.pre_confirm_check()
    def _20_check_draft_line_files(self):
        """Refuse to confirm while a file of a line is a draft.

        :raises UserError: naming the draft files of the Primary, Current
            File and data lines
        """
        self.ensure_one()
        drafts = (
            self.env["general_audit_ws_f5a3cee.line_file"]
            .sudo()
            .search([("worksheet_id", "=", self.id), ("state", "=", "draft")])
        )
        if drafts:
            names = [
                "- %s: %s"
                % (
                    item.detail_line_id.name
                    or item.primary_id.description
                    or item.current_id.description,
                    item.name,
                )
                for item in drafts
            ]
            error_message = (
                _(
                    """
Context: Confirm a Data Collection
Database ID: %s
Problem: These files are not verified yet:
%s
Solution: Verify or delete the files, then confirm the Data Collection
"""
                )
                % (self.id, "\n".join(names))
            )
            raise UserError(error_message)

    @ssi_decorator.pre_confirm_check()
    def _30_check_has_lines(self):
        """Refuse to confirm a worksheet without any line.

        :raises UserError: if there is no Primary, Permanent File, Current
            File or data line
        """
        self.ensure_one()
        record = self.sudo()
        if not (
            record.primary_ids
            or record.permanent_ids
            or record.current_ids
            or record.detail_ids.line_ids
        ):
            error_message = (
                _(
                    """
Context: Confirm a Data Collection
Database ID: %s
Problem: The Data Collection has no lines
Solution: Use Populate or add lines, then confirm the Data Collection
"""
                )
                % (self.id,)
            )
            raise UserError(error_message)

    @ssi_decorator.pre_approve_check()
    def _10_check_void_archived_files(self):
        """Refuse to approve while the archive holds a void document.

        :raises UserError: naming the void documents of the Permanent File
            lines
        """
        self.ensure_one()
        names = []
        for line in self.sudo().permanent_ids.filtered("snapshot_taken"):
            voided = line.snapshot_item_ids.filtered(lambda item: item.state == "void")
            names += ["- %s: %s" % (line.description, item.name) for item in voided]
        if names:
            error_message = (
                _(
                    """
Context: Approve a Data Collection
Database ID: %s
Problem: These archived Permanent File documents were voided:
%s
Solution: Reject the Data Collection, then restart and confirm it again
"""
                )
                % (self.id, "\n".join(names))
            )
            raise UserError(error_message)

    @ssi_decorator.post_confirm_action()
    def _10_take_permanent_file_snapshot(self):
        """Keep the files and completion of the Permanent File lines."""
        self.ensure_one()
        self.permanent_ids._take_snapshot()

    @ssi_decorator.post_cancel_action()
    def _10_take_permanent_file_snapshot_on_cancel(self):
        """Archive the verified files of a worksheet cancelled unconfirmed.

        Draft files are left out, so cancelling does not lock them.
        """
        self.ensure_one()
        self.permanent_ids.filtered(
            lambda line: not line.snapshot_taken
        )._take_snapshot(verified_only=True)

    @ssi_decorator.post_reject_action()
    def _10_clear_permanent_file_snapshot_on_reject(self):
        """Drop the archive of the Permanent File lines once rejected."""
        self.ensure_one()
        if self.state == "reject":
            self._clear_permanent_file_snapshot()

    @ssi_decorator.post_restart_action()
    def _10_clear_permanent_file_snapshot_on_restart(self):
        """Drop the archive of the Permanent File lines once restarted."""
        self.ensure_one()
        self._clear_permanent_file_snapshot()

    def _clear_permanent_file_snapshot(self):
        """Drop the archived files and record their list in the chatter."""
        self.ensure_one()
        lines = self.sudo().permanent_ids.filtered("snapshot_taken")
        if not lines:
            return
        entries = [
            "<li>%s: %s</li>"
            % (
                html_escape(line.description),
                html_escape(
                    ", ".join(
                        name for _item_id, name in line.snapshot_item_ids.name_get()
                    )
                    or "-"
                ),
            )
            for line in lines
        ]
        body = "<p>%s</p><ul>%s</ul>" % (
            html_escape(
                _("Archived Permanent Files removed from the Data Collection:")
            ),
            "".join(entries),
        )
        self.message_post(body=body, subtype_xmlid="mail.mt_note")
        lines._clear_snapshot()

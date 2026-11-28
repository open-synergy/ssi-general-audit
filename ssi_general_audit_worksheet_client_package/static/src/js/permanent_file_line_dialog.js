/* Copyright 2026 OpenSynergy Indonesia
 * Copyright 2026 PT. Simetri Sinergi Indonesia
 * License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html). */

odoo.define(
    "ssi_general_audit_worksheet_client_package.permanent_file_line_dialog",
    function (require) {
        "use strict";

        var dialogs = require("web.view_dialogs");

        // Lines whose dialog holds actions that change the list behind it.
        var LINE_MODELS = [
            "general_audit_ws_f5a3cee.permanent",
            "general_audit_ws_f5a3cee.primary",
            "general_audit_ws_f5a3cee.current",
            "general_audit_ws_f5a3cee.detail",
            "general_audit_ws_f5a3cee.detail_line",
        ];

        dialogs.FormViewDialog.include({
            /**
             * Render the parent form again once a line of the Data Collection
             * worksheet is closed. The actions on the files reload the line,
             * but the list behind the dialog keeps showing the old Files and
             * Completed values. The counter of completed data lines of a
             * Details line is computed on the server, so closing a Details
             * line in a read-only form loads the worksheet again. A form in
             * edit mode is not loaded again, to keep its unsaved changes.
             *
             * @override
             */
            destroy: function () {
                var parent = this.getParent();
                var isLine = LINE_MODELS.indexOf(this.res_model) !== -1;
                var isDetail = this.res_model === "general_audit_ws_f5a3cee.detail";
                this._super.apply(this, arguments);
                if (isLine && parent && parent.update && !parent.isDestroyed()) {
                    if (isDetail && parent.mode === "readonly") {
                        parent.reload();
                    } else {
                        parent.update({}, {reload: false});
                    }
                }
            },
        });
    }
);

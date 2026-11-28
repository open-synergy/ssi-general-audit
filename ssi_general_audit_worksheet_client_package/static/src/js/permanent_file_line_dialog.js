/* Copyright 2026 OpenSynergy Indonesia
 * Copyright 2026 PT. Simetri Sinergi Indonesia
 * License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html). */

odoo.define(
    "ssi_general_audit_worksheet_client_package.permanent_file_line_dialog",
    function (require) {
        "use strict";

        var dialogs = require("web.view_dialogs");

        dialogs.FormViewDialog.include({
            /**
             * Render the worksheet again once a Permanent File line is closed.
             * The actions on the files reload the line, but the list behind the
             * dialog keeps showing the old Files and Completed values.
             *
             * @override
             */
            destroy: function () {
                var parent = this.getParent();
                var isLine = this.res_model === "general_audit_ws_f5a3cee.permanent";
                this._super.apply(this, arguments);
                if (isLine && parent && parent.update && !parent.isDestroyed()) {
                    parent.update({}, {reload: false});
                }
            },
        });
    }
);

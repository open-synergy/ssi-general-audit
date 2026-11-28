/* Copyright 2026 OpenSynergy Indonesia
 Copyright 2026 PT. Simetri Sinergi Indonesia
 * License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html). */

odoo.define(
    "ssi_general_audit_worksheet_client_package.general_audit_ws_f5a3cee_line_file_tour",
    function (require) {
        "use strict";

        var tour = require("web_tour.tour");

        var noop = function () {
            // Assertion only; do not trigger the default click action.
        };

        // A row of the file list of a line.
        function row(name) {
            return (
                ".o_field_widget[name='file_ids'] .o_data_row:contains(" + name + ")"
            );
        }

        // Flows 1 and 2, shared by every line file instruction.
        function openWorksheet() {
            return [
                // Flow 1 - Open the Data Collection menu.
                tour.stepUtils.showAppsMenuItem(),
                {
                    content: "Open the Risk Assessment app",
                    trigger:
                        '.o_app[data-menu-xmlid="ssi_general_audit.menu_risk_assesment_root"]',
                },
                {
                    content:
                        "Open the overflow menu if Client Assistance Package is folded",
                    trigger:
                        ".o_menu_sections > li > " +
                        '[data-menu-xmlid="ssi_general_audit.menu_general_audit_client_package"], ' +
                        ".o_menu_sections li.o_extra_menu_items > a",
                    run: function () {
                        if (this.$anchor.closest("li").hasClass("o_extra_menu_items")) {
                            this.$anchor[0].click();
                        }
                    },
                },
                {
                    content:
                        "Open the Client Assistance Package section if it is not folded",
                    trigger:
                        ".o_menu_sections > li > " +
                        '[data-menu-xmlid="ssi_general_audit.menu_general_audit_client_package"]' +
                        ":not(.dropdown-item), " +
                        ".o_menu_sections li.o_extra_menu_items.show > ul",
                    run: function () {
                        if (this.$anchor.is("[data-menu-xmlid]")) {
                            this.$anchor[0].click();
                        }
                    },
                },
                {
                    content: "Open the Data Collection menu",
                    trigger:
                        ".o_menu_sections " +
                        "[data-menu-xmlid='ssi_general_audit_worksheet_client_package" +
                        ".general_audit_ws_f5a3cee_menu']",
                },
                // Flow 2 - Open the worksheet to work on.
                {
                    content: "Open the worksheet",
                    trigger:
                        ".o_list_view .o_data_row:contains(TOUR-LINE-FILE) " +
                        ".o_data_cell:first",
                    extra_trigger:
                        ".o_control_panel .breadcrumb-item.active:contains(Data Collection)",
                },
                {
                    content: "Status is On Progress",
                    trigger:
                        ".o_statusbar_status .o_arrow_button[data-value='open'].btn-primary",
                    run: noop,
                },
            ];
        }

        // IK: docs/general_audit_ws_f5a3cee_line_file/01-verify.md
        tour.register(
            "ssi_general_audit_worksheet_client_package_line_file_verify",
            {
                test: true,
                url: "/web",
            },
            openWorksheet().concat([
                // Flow 3 - Open the line that holds the file, here a Client
                // Assistance Package line in the Primary tab.
                {
                    content: "Open the Primary tab",
                    trigger: ".o_notebook .nav-tabs a:contains(Primary)",
                },
                {
                    content: "Open the Primary line",
                    trigger:
                        ".tab-pane.active .o_field_widget[name='primary_ids'] " +
                        ".o_data_row:contains(Tour verify line) " +
                        ".o_data_cell:contains(Tour verify line)",
                },
                // Flow 4 - The file can be downloaded. The button is not
                // clicked: a download has no end signal in the page.
                {
                    content: "The Download button is available",
                    trigger: row("TOUR-LF-VERIFY") + " button[name='action_download']",
                    run: noop,
                },
                // Flow 5 - Verify the file.
                {
                    content: "Click Verify",
                    trigger: row("TOUR-LF-VERIFY") + " button[name='action_verify']",
                },
                // Post-Condition - the file is Verified and cannot be deleted.
                {
                    content: "The file is Verified",
                    trigger:
                        row("TOUR-LF-VERIFY") +
                        ":contains(Verified):not(:has(button[name='action_delete']:visible))",
                    run: noop,
                },
                {
                    content: "Date is filled and locked",
                    trigger:
                        ".o_field_widget.o_readonly_modifier[name='date']" +
                        ":not(.o_field_empty)",
                    run: noop,
                },
                {
                    content: "Close the line",
                    trigger: ".modal-footer button:contains(Close)",
                    in_modal: false,
                },
                {
                    content: "The line lists the file",
                    extra_trigger: "body:not(.modal-open)",
                    trigger:
                        ".tab-pane.active .o_field_widget[name='primary_ids'] " +
                        ".o_data_row:contains(Tour verify line):contains(TOUR-LF-VERIFY)",
                    run: noop,
                },
            ])
        );

        // IK: docs/general_audit_ws_f5a3cee_line_file/02-cancel-verification.md
        tour.register(
            "ssi_general_audit_worksheet_client_package_line_file_cancel_verification",
            {
                test: true,
                url: "/web",
            },
            openWorksheet().concat([
                // Flow 3 - Open the line that holds the file, here a Current
                // File line in the Permanent/Current tab.
                {
                    content: "Open the Permanent/Current tab",
                    trigger: ".o_notebook .nav-tabs a:contains(Permanent/Current)",
                },
                {
                    content: "Open the Current File line",
                    trigger:
                        ".tab-pane.active .o_field_widget[name='current_ids'] " +
                        ".o_data_row:contains(Tour cancel line) " +
                        ".o_data_cell:contains(Tour cancel line)",
                },
                // Flow 4 - Cancel the verification of the file.
                {
                    content: "Click Cancel Verification",
                    trigger: row("TOUR-LF-CANCEL") + " button[name='action_unverify']",
                },
                // Flow 5 - Confirm the dialog.
                {
                    content: "Click Ok",
                    trigger:
                        ".modal:contains(Cancel the verification of this file) " +
                        ".modal-footer button.btn-primary:contains(Ok)",
                    in_modal: false,
                },
                // Post-Condition - the file is a Draft again.
                {
                    content: "The file is a Draft",
                    trigger: row("TOUR-LF-CANCEL") + ":contains(Draft)",
                    extra_trigger:
                        "body:not(:contains(Cancel the verification of this file))",
                    run: noop,
                },
                {
                    content: "Date is empty without verified file",
                    trigger:
                        ".o_form_view:has(.o_field_widget[name='date'].o_field_empty) " +
                        ".o_field_widget[name='file_ids']",
                    run: noop,
                },
            ])
        );

        // IK: docs/general_audit_ws_f5a3cee_line_file/03-delete.md
        tour.register(
            "ssi_general_audit_worksheet_client_package_line_file_delete",
            {
                test: true,
                url: "/web",
            },
            openWorksheet().concat([
                // Flow 3 - Open the line that holds the file, here a data line
                // of an account type in the Details tab.
                {
                    content: "Open the Details tab",
                    trigger: ".o_notebook .nav-tabs a:contains(Details)",
                },
                {
                    content: "Open the account type",
                    trigger:
                        ".tab-pane.active .o_field_widget[name='detail_ids'] " +
                        ".o_data_row:contains(TOUR-LINE-FILE) .o_data_cell:first",
                },
                {
                    content: "Open the data line",
                    // 14.0 searches inside the open dialog, so the trigger
                    // must not be prefixed with ".modal".
                    trigger:
                        ".o_field_widget[name='line_ids'] " +
                        ".o_data_row:contains(Tour account item) " +
                        ".o_data_cell:contains(Tour account item)",
                },
                // Flow 4 - Delete the file.
                {
                    content: "Click Delete",
                    trigger: row("TOUR-LF-DELETE") + " button[name='action_delete']",
                },
                // Flow 5 - Confirm the dialog.
                {
                    content: "Click Ok",
                    trigger:
                        ".modal:contains(Delete this file from the line) " +
                        ".modal-footer button.btn-primary:contains(Ok)",
                    in_modal: false,
                },
                // Post-Condition - the file left the list of the line.
                {
                    content: "The file is not listed",
                    trigger:
                        ".o_field_widget[name='file_ids']" +
                        ":not(:has(.o_data_row:contains(TOUR-LF-DELETE)))",
                    extra_trigger:
                        "body:not(:contains(Delete this file from the line))",
                    run: noop,
                },
            ])
        );
    }
);

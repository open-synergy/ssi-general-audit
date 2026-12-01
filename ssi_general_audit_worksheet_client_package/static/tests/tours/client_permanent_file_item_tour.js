/* Copyright 2026 OpenSynergy Indonesia
 Copyright 2026 PT. Simetri Sinergi Indonesia
 * License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html). */

odoo.define(
    "ssi_general_audit_worksheet_client_package.client_permanent_file_item_tour",
    function (require) {
        "use strict";

        var tour = require("web_tour.tour");

        var noop = function () {
            // Assertion only; do not trigger the default click action.
        };
        var line =
            ".o_field_widget[name='permanent_ids'] " +
            ".o_data_row:contains(Tour permanent item)";

        // A row of the document list of the repository form.
        function row(name) {
            return (
                ".o_field_widget[name='item_ids'] .o_data_row:contains(" + name + ")"
            );
        }

        // The wizard of an action is closed. The dialog of the line stays open.
        var wizardClosed = "body:not(:has(button[name='action_submit']))";

        // Flows 1 to 3, shared by every document instruction.
        function openLine() {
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
                // Flow 2 - Open a worksheet of the client.
                {
                    content: "Open the worksheet",
                    trigger:
                        ".o_list_view .o_data_row:contains(TOUR-PF-DOCUMENT) " +
                        ".o_data_cell:first",
                    extra_trigger:
                        ".o_control_panel .breadcrumb-item.active:contains(Data Collection)",
                },
                {
                    content: "Open the Permanent/Current tab",
                    trigger: ".o_notebook .nav-tabs a:contains(Permanent/Current)",
                    extra_trigger:
                        ".o_statusbar_status .o_arrow_button[data-value='open'].btn-primary",
                },
                // Flow 3 - Open the Permanent File line.
                {
                    content: "Open the Permanent File line",
                    trigger: ".tab-pane.active " + line + " .o_data_cell:first",
                },
            ];
        }

        // IK: docs/client_permanent_file_item/01-verify.md
        tour.register(
            "ssi_general_audit_worksheet_client_package_permanent_file_item_verify",
            {
                test: true,
                url: "/web",
            },
            openLine().concat([
                // Flow 4 - The document can be downloaded. The button is not
                // clicked: a download has no end signal in the page.
                {
                    content: "The Download button is available",
                    trigger: row("TOUR-DOC-VERIFY") + " button[name='action_download']",
                    run: noop,
                },
                // Flow 5 - Verify the document.
                {
                    content: "Click Verify",
                    trigger: row("TOUR-DOC-VERIFY") + " button[name='action_verify']",
                },
                // Post-Condition - the document is Verified.
                {
                    content: "The document is Verified",
                    trigger: row("TOUR-DOC-VERIFY") + ":contains(Verified)",
                    run: noop,
                },
                {
                    content: "Date of the line is filled and locked",
                    trigger:
                        ".o_field_widget.o_readonly_modifier[name='date']" +
                        ":not(.o_field_empty)",
                    run: noop,
                },
            ])
        );

        // IK: docs/client_permanent_file_item/02-retire.md
        tour.register(
            "ssi_general_audit_worksheet_client_package_permanent_file_item_retire",
            {
                test: true,
                url: "/web",
            },
            openLine().concat([
                // Flow 4 - Retire.
                {
                    content: "Click Retire",
                    trigger:
                        row("TOUR-DOC-RETIRE") +
                        " button[name='action_open_retire_wizard']",
                },
                // Flow 5 - Valid Until. Searched inside the open dialog.
                {
                    content: "Fill in Valid Until",
                    trigger: "input[name='date_end']",
                    run: "text 06/30/2026",
                },
                // Flow 6 - Reason.
                {
                    content: "Fill in the Reason",
                    trigger: "textarea[name='reason']",
                    run: "text The document no longer applies",
                },
                // Flow 7 - Submit.
                {
                    content: "Click Submit",
                    trigger: "button[name='action_submit']",
                },
                // Post-Condition of step 7 - the chosen Valid Until is shown.
                {
                    content: "Valid Until is shown",
                    trigger: row("TOUR-DOC-RETIRE") + ":contains(06/30/2026)",
                    extra_trigger: wizardClosed,
                    run: noop,
                },
                // Flow 8 - Cancel the retirement.
                {
                    content: "Click Cancel Retirement",
                    trigger: row("TOUR-DOC-RETIRE") + " button[name='action_unretire']",
                },
                {
                    content: "Click Ok",
                    trigger: ".modal-footer button.btn-primary:contains(Ok)",
                    in_modal: false,
                },
                // Post-Condition of step 8 - no Valid Until anymore.
                {
                    content: "Valid Until is empty again",
                    trigger:
                        row("TOUR-DOC-RETIRE") +
                        ":not(:contains(06/30/2026)) " +
                        "button[name='action_open_retire_wizard']",
                    extra_trigger: "body:not(:contains(Cancel the retirement of))",
                    run: noop,
                },
            ])
        );

        // IK: docs/client_permanent_file_item/03-replace.md
        // The tour stops once the wizard shows its fields: choosing a file
        // cannot be driven from a tour, so the dialog is closed again.
        tour.register(
            "ssi_general_audit_worksheet_client_package_permanent_file_item_replace",
            {
                test: true,
                url: "/web",
            },
            openLine().concat([
                // Flow 4 - Replace.
                {
                    content: "Click Replace",
                    trigger:
                        row("TOUR-DOC-REPLACE") +
                        " button[name='action_open_replace_wizard']",
                },
                // Flow 5 to 7 - the fields of the new version are asked.
                {
                    content: "The new file and its first day are asked",
                    trigger: ".o_field_widget[name='datas']",
                    extra_trigger: "input[name='date_start']",
                    run: noop,
                },
                {
                    content: "Close the dialog",
                    trigger: ".modal-footer button:contains(Cancel)",
                    in_modal: false,
                },
                {
                    content: "The line is shown again",
                    trigger: row("TOUR-DOC-REPLACE") + ":contains(Verified)",
                    extra_trigger: wizardClosed,
                    run: noop,
                },
            ])
        );

        // IK: docs/client_permanent_file_item/04-void.md
        tour.register(
            "ssi_general_audit_worksheet_client_package_permanent_file_item_void",
            {
                test: true,
                url: "/web",
            },
            openLine().concat([
                // Flow 4 - Void.
                {
                    content: "Click Void",
                    trigger:
                        row("TOUR-DOC-VOID") +
                        " button[name='action_open_void_wizard']",
                },
                // Flow 5 - Reason.
                {
                    content: "Fill in the Reason",
                    trigger: "textarea[name='reason']",
                    run: "text Entered by mistake",
                },
                // Flow 6 - Submit.
                {
                    content: "Click Submit",
                    trigger: "button[name='action_submit']",
                },
                // Post-Condition - the document leaves Files of the line.
                {
                    content: "The document left the line",
                    trigger:
                        ".o_field_widget[name='item_ids']" +
                        ":not(:has(.o_data_row:contains(TOUR-DOC-VOID)))",
                    extra_trigger: wizardClosed,
                    run: noop,
                },
                // Flow 7 - Close the line and open the Repository Menu.
                {
                    content: "Close the line",
                    trigger: ".modal-footer button:contains(Close)",
                    in_modal: false,
                },
                tour.stepUtils.showAppsMenuItem(),
                {
                    content: "Open the Configuration app",
                    trigger:
                        '.o_app[data-menu-xmlid="ssi_general_audit.menu_general_audit_configuration"]',
                    extra_trigger: "body:not(.modal-open)",
                },
                {
                    // Standard & Regulation may be folded into the "+"
                    // overflow dropdown. Open it only when the section is not
                    // directly visible.
                    content:
                        "Open the overflow menu if Standard & Regulation is folded",
                    // The first screen of the app replaces the worksheet. Its
                    // loading would close a dropdown opened too early.
                    extra_trigger:
                        ".o_action_manager" +
                        ":not(:has(.o_field_widget[name='permanent_ids']))",
                    trigger:
                        ".o_menu_sections > li > " +
                        '[data-menu-xmlid="ssi_general_audit.menu_configuration_std_regulation"], ' +
                        ".o_menu_sections li.o_extra_menu_items > a",
                    run: function () {
                        if (this.$anchor.closest("li").hasClass("o_extra_menu_items")) {
                            this.$anchor[0].click();
                        }
                    },
                },
                {
                    content:
                        "Open the Standard & Regulation section if it is not folded",
                    trigger:
                        ".o_menu_sections > li > " +
                        '[data-menu-xmlid="ssi_general_audit.menu_configuration_std_regulation"]' +
                        ":not(.dropdown-item), " +
                        ".o_menu_sections li.o_extra_menu_items.show > ul",
                    run: function () {
                        if (this.$anchor.is("[data-menu-xmlid]")) {
                            this.$anchor[0].click();
                        }
                    },
                },
                {
                    content: "Open the Permanent File Repositories menu",
                    trigger:
                        ".o_menu_sections " +
                        "[data-menu-xmlid='ssi_general_audit_worksheet_client_package" +
                        ".client_permanent_file_menu']",
                },
                // Flow 8 - Search the client and open its repository.
                {
                    content: "Search the client",
                    trigger: ".o_searchview_input",
                    extra_trigger:
                        ".o_control_panel .breadcrumb-item.active" +
                        ":contains(Permanent File Repositories)",
                    run: "text TOUR-PF-DOCUMENT",
                },
                {
                    content: "Search by Client",
                    trigger: ".o_searchview_autocomplete li:contains(Client):first",
                },
                {
                    content: "Open the repository of the item",
                    trigger:
                        ".o_list_view .o_data_row:contains(Tour permanent item) " +
                        ".o_data_cell:first",
                    extra_trigger: ".o_searchview_facet:contains(TOUR-PF-DOCUMENT)",
                },
                // Post-Condition - the document is Void.
                {
                    content: "The document is Void",
                    trigger: row("TOUR-DOC-VOID") + ":contains(Void)",
                    extra_trigger: "body:not(.modal-open)",
                    run: noop,
                },
            ])
        );
    }
);

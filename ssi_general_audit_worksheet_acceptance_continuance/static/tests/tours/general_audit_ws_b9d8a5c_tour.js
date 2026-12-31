/* Copyright 2026 OpenSynergy Indonesia
 * Copyright 2026 PT. Simetri Sinergi Indonesia
 * License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html). */

odoo.define(
    "ssi_general_audit_worksheet_acceptance_continuance.general_audit_ws_b9d8a5c_tour",
    function (require) {
        "use strict";

        var tour = require("web_tour.tour");

        // IK: docs/general_audit_ws_b9d8a5c/01-create.md
        tour.register(
            "ssi_general_audit_worksheet_acceptance_continuance_b9d8a5c_create",
            {
                test: true,
                url: "/web",
            },
            [
                // Flow 1 - Open the Pre-Engagement > Client Acceptance > Competency, Availability and Independency Of Assignment Team menu.
                // "Client Acceptance" (has children) renders as a
                // dropdown section; the leaf below it has
                // data-menu-xmlid and is directly clickable.
                tour.stepUtils.showAppsMenuItem(),
                {
                    content: "Open the Pre-Engagement app",
                    trigger:
                        '.o_app[data-menu-xmlid="ssi_general_audit.menu_preliminary_engagement_root"]',
                },
                {
                    content: "Open the Client Acceptance menu",
                    trigger:
                        ".o_menu_sections " +
                        '[data-menu-xmlid="ssi_general_audit.menu_general_audit_client_acceptance"]',
                },
                {
                    content:
                        "Open the Competency, Availability and Independency Of Assignment Team menu",
                    trigger:
                        ".o_menu_sections " +
                        "[data-menu-xmlid='ssi_general_audit_worksheet_acceptance_continuance" +
                        ".general_audit_ws_b9d8a5c_menu']",
                },
                {
                    content: "The worksheet list is displayed",
                    trigger:
                        ".o_control_panel .breadcrumb-item.active:contains(Competency)",
                    extra_trigger: ".o_list_view",
                    run: function () {
                        // Assertion only; do not trigger the default click action.
                    },
                },

                // Flow 2 - Click the Create button. (14.0 label: "Create")
                {
                    content: "Click the Create button",
                    trigger: ".o_list_button_add",
                    extra_trigger: ".o_list_view",
                },
                {
                    content: "A new record form is open",
                    trigger: ".o_form_view.o_form_editable",
                    run: function () {
                        // Assertion only; do not trigger the default click action.
                    },
                },

                // Flow 3 - Fill in the required General Audit field.
                {
                    content: "Select the General Audit",
                    trigger: ".o_field_many2one[name='general_audit_id'] input",
                    run: "text TOUR-B9D8A5C-GA",
                },
                {
                    content: "Pick the General Audit from the dropdown",
                    trigger:
                        ".ui-autocomplete .ui-menu-item a:contains(TOUR-B9D8A5C-GA)",
                    in_modal: false,
                },

                // Flow 4/5 - Save. The auto-filled Accountant, Partner and
                // Title values are not asserted: tours do not test values.
                {
                    content: "Save the record",
                    trigger: ".o_form_button_save",
                },

                // Post-Condition - a new record is created in Draft status.
                {
                    content: "Status is Draft",
                    trigger:
                        ".o_statusbar_status .o_arrow_button[data-value='draft'].btn-primary",
                    run: function () {
                        // Assertion only; do not trigger the default click action.
                    },
                },
            ]
        );

        // IK: docs/general_audit_ws_b9d8a5c/04-select-audit-certification.md
        tour.register(
            "ssi_general_audit_worksheet_acceptance_continuance_b9d8a5c_select_audit_certification",
            {
                test: true,
                url: "/web",
            },
            [
                // Flow 1 - Open the menu.
                tour.stepUtils.showAppsMenuItem(),
                {
                    content: "Open the Pre-Engagement app",
                    trigger:
                        '.o_app[data-menu-xmlid="ssi_general_audit.menu_preliminary_engagement_root"]',
                },
                {
                    content: "Open the Client Acceptance menu",
                    trigger:
                        ".o_menu_sections " +
                        '[data-menu-xmlid="ssi_general_audit.menu_general_audit_client_acceptance"]',
                },
                {
                    content:
                        "Open the Competency, Availability and Independency Of Assignment Team menu",
                    trigger:
                        ".o_menu_sections " +
                        "[data-menu-xmlid='ssi_general_audit_worksheet_acceptance_continuance" +
                        ".general_audit_ws_b9d8a5c_menu']",
                },
                {
                    content: "The worksheet list is displayed",
                    trigger:
                        ".o_control_panel .breadcrumb-item.active:contains(Competency)",
                    extra_trigger: ".o_list_view",
                    run: function () {
                        // Assertion only; do not trigger the default click action.
                    },
                },

                // Flow 2 - Open the worksheet to work on.
                {
                    content: "Open the worksheet",
                    trigger:
                        ".o_data_row:contains(TOUR-B9D8A5C-CERT) .o_data_cell:first",
                },

                // Flow 3 - Open the List of KAP Personnel tab.
                {
                    content: "Open the List of KAP Personnel tab",
                    trigger: ".o_notebook .nav-link:contains(List of KAP Personnel)",
                    extra_trigger: ".o_form_view",
                },

                // Flow 4 - Click Select Certifications on the personnel row.
                {
                    content: "Click Select Certifications",
                    trigger:
                        ".o_data_row:contains(Tour Certified Auditor) " +
                        "button[name='action_select_audit_certification']",
                },

                // Flow 5 - The file of the certification can be downloaded from
                // the dialog.
                {
                    content: "The certificate file is linked",
                    trigger:
                        ".o_field_widget[name='audit_certification_ids'] " +
                        ".o_certification_files a[href*='/web/content']",
                    run: function () {
                        // Assertion only; do not trigger the default click action.
                    },
                },

                // Flow 5 - Tick the certification; the certification of another
                // employee must not be listed.
                {
                    content: "Tick the certification",
                    trigger:
                        ".o_field_widget[name='audit_certification_ids']" +
                        ":not(:contains(Tour Foreign Certificate)) " +
                        "label:contains(Tour Audit Certificate)",
                },

                // Flow 6 - Save the dialog.
                {
                    content: "Save the dialog",
                    trigger: ".modal-footer button.btn-primary:contains(Save)",
                    extra_trigger: ".modal .custom-control-input:checked",
                },

                // Post-Condition - the row shows the certification.
                {
                    content: "The certification is shown on the personnel row",
                    trigger:
                        ".o_data_row:contains(Tour Certified Auditor) " +
                        ".o_field_many2manytags:contains(Tour Audit Certificate)",
                    extra_trigger: "body:not(.modal-open)",
                    run: function () {
                        // Assertion only; do not trigger the default click action.
                    },
                },
            ]
        );
    }
);

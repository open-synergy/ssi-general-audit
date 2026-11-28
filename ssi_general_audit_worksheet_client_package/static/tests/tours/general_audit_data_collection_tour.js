/* Copyright 2026 OpenSynergy Indonesia
 * Copyright 2026 PT. Simetri Sinergi Indonesia
 * License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html). */

odoo.define(
    "ssi_general_audit_worksheet_client_package.general_audit_data_collection_tour",
    function (require) {
        "use strict";

        var tour = require("web_tour.tour");

        // IK: docs/general_audit_data_collection/01-create.md
        tour.register(
            "ssi_general_audit_worksheet_client_package_data_collection_create",
            {
                test: true,
                url: "/web",
            },
            [
                // Flow 1 - Open the Configuration > Standard & Regulation > Data Collections > Data Collections menu.
                // "Standard & Regulation" (has children) renders as a dropdown
                // section; the leaf below it has data-menu-xmlid and is
                // directly clickable.
                tour.stepUtils.showAppsMenuItem(),
                {
                    content: "Open the Configuration app",
                    trigger:
                        '.o_app[data-menu-xmlid="ssi_general_audit.menu_general_audit_configuration"]',
                },
                {
                    // Standard & Regulation may be folded into the "+"
                    // overflow dropdown. Open it only when the section is not
                    // directly visible.
                    content:
                        "Open the overflow menu if Standard & Regulation is folded",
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
                    content: "Open the Data Collections menu",
                    trigger:
                        ".o_menu_sections " +
                        "[data-menu-xmlid='ssi_general_audit_worksheet_client_package" +
                        ".general_audit_data_collection_menu']",
                },
                {
                    content: "The Data Collections list is displayed",
                    trigger:
                        ".o_control_panel .breadcrumb-item.active:contains(Data Collections)",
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

                // Flow 3 - Fill in the required fields. Type keeps its default
                // (Account Type), so Category is shown and required.
                {
                    content: "Fill in the Name",
                    trigger: ".o_field_widget[name='name']",
                    extra_trigger: ".o_form_view.o_form_editable",
                    run: "text TOUR-NEW-DC",
                },
                {
                    content: "Fill in the Code",
                    trigger: ".o_field_widget[name='code']",
                    run: "text /",
                },
                {
                    content: "Select the Account Type",
                    trigger: ".o_field_many2one[name='account_type_id'] input",
                    run: "text Test Account Type - TOUR-DC",
                },
                {
                    content: "Pick the Account Type from the dropdown",
                    trigger:
                        ".ui-autocomplete .ui-menu-item a:contains(Test Account Type - TOUR-DC)",
                    in_modal: false,
                },
                {
                    content: "Select the Category",
                    trigger: ".o_field_many2one[name='category_id'] input",
                    run: "text Test Category - TOUR-DC",
                },
                {
                    content: "Pick the Category from the dropdown",
                    trigger:
                        ".ui-autocomplete .ui-menu-item a:contains(Test Category - TOUR-DC)",
                    in_modal: false,
                },

                // Flow 3 - Valid From and Valid Until are shown only for type
                // Permanent File, so they stay hidden here.
                {
                    content: "The validity period is hidden",
                    trigger:
                        ".o_form_view" +
                        ":has(.o_field_widget[name='date_start'].o_invisible_modifier)" +
                        ":has(.o_field_widget[name='date_end'].o_invisible_modifier)",
                    run: function () {
                        // Assertion only; do not trigger the default click action.
                    },
                },

                // Flow 4 - Save.
                {
                    content: "Save the record",
                    trigger: ".o_form_button_save",
                },

                // Post-Condition - the record is really saved: the pager
                // appears and the breadcrumb is no longer "New".
                {
                    content: "The record is saved (pager shown)",
                    trigger: ".o_control_panel .o_pager_counter",
                    extra_trigger: ".o_form_view",
                    run: function () {
                        // Assertion only; do not trigger the default click action.
                    },
                },
                {
                    content: "The breadcrumb is not New",
                    trigger:
                        ".o_control_panel .breadcrumb-item.active:not(:contains(New))",
                    run: function () {
                        // Assertion only; do not trigger the default click action.
                    },
                },
            ]
        );
    }
);

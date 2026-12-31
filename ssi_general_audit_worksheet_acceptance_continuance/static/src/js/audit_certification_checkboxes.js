/* Copyright 2026 OpenSynergy Indonesia
 * Copyright 2026 PT. Simetri Sinergi Indonesia
 * License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html). */

odoo.define(
    "ssi_general_audit_worksheet_acceptance_continuance.audit_certification_checkboxes",
    function (require) {
        "use strict";

        var fieldRegistry = require("web.field_registry");
        var relationalFields = require("web.relational_fields");

        // Checklist of certifications with the download links of their files.
        var AuditCertificationCheckboxes = relationalFields.FieldMany2ManyCheckBoxes.extend(
            {
                willStart: function () {
                    return Promise.all([
                        this._super.apply(this, arguments),
                        this._fetchFiles(),
                    ]);
                },

                // Fill this.files with {certification id: [attachment, ...]} for
                // the certifications listed in the checklist.
                _fetchFiles: function () {
                    var self = this;
                    this.files = {};
                    var ids = this.record.specialData[this.name].map(function (value) {
                        return value[0];
                    });
                    return this._rpc({
                        model: this.field.relation,
                        method: "search_read",
                        domain: [["id", "in", ids]],
                        fields: ["attachment_ids"],
                    }).then(function (certifications) {
                        var attachmentIds = _.flatten(
                            _.pluck(certifications, "attachment_ids")
                        );
                        return self
                            ._rpc({
                                model: "ir.attachment",
                                method: "search_read",
                                domain: [["id", "in", attachmentIds]],
                                fields: ["name"],
                            })
                            .then(function (attachments) {
                                var byId = _.indexBy(attachments, "id");
                                certifications.forEach(function (certification) {
                                    self.files[certification.id] = _.compact(
                                        certification.attachment_ids.map(function (id) {
                                            return byId[id];
                                        })
                                    );
                                });
                            });
                    });
                },

                _renderCheckboxes: function () {
                    var self = this;
                    this._super.apply(this, arguments);
                    this.$("input").each(function () {
                        var files = self.files[$(this).data("record-id")];
                        if (_.isEmpty(files)) {
                            return;
                        }
                        var $files = $("<div/>", {class: "o_certification_files ml-4"});
                        files.forEach(function (file) {
                            $("<a/>", {
                                href: "/web/content/" + file.id + "?download=true",
                                class: "d-inline-block mr-3",
                            })
                                .append($("<i/>", {class: "fa fa-download mr-1"}))
                                .append($("<span/>", {text: file.name}))
                                .appendTo($files);
                        });
                        $(this).parent().after($files);
                    });
                },
            }
        );

        fieldRegistry.add(
            "audit_certification_checkboxes",
            AuditCertificationCheckboxes
        );

        return AuditCertificationCheckboxes;
    }
);

# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from odoo import models


class BasePartnerMergeAutomaticWizard(models.TransientModel):
    # Extension of the partner merge wizard: merging two clients must leave
    # one Permanent File repository per company and master item.

    _inherit = [
        "base.partner.merge.automatic.wizard",
    ]

    def _merge(self, partner_ids, dst_partner=None, extra_checks=True):
        """Merge the Permanent File repositories after the partners.

        The core wizard moves the repositories of the merged partners with
        plain SQL, which leaves several of them on the surviving partner and
        does not recompute their allowed users.

        :param list partner_ids: ids of the partners to merge
        :param dst_partner: partner that survives the merge, if chosen
        :param bool extra_checks: whether the core sanity checks apply
        :return: result of the parent _merge
        """
        result = super()._merge(
            partner_ids, dst_partner=dst_partner, extra_checks=extra_checks
        )
        survivors = self.env["res.partner"].browse(partner_ids).exists()
        self.env["client_permanent_file"]._merge_partner_files(survivors)
        return result

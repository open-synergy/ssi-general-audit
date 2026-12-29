# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
#
# Migration: 14.0.2.8.3 -> 14.0.2.8.4
#
# Changes: ``general_audit_ws_a58e29c.link_3_id`` (Many2one) is replaced by
# ``link_3_ids`` (Many2many). The new relation table starts empty and the
# compute only reacts to ``general_audit_id``, so existing worksheets are
# filled here.

import logging

from openupgradelib import openupgrade

_logger = logging.getLogger(__name__)


@openupgrade.migrate()
def migrate(env, version):
    """Fill the Significant Account links of existing Control Risk records.

    :param env: the migration environment
    :param version: the version being migrated from (unused)
    :return: nothing
    """
    worksheets = env["general_audit_ws_a58e29c"].search([])
    env.add_to_compute(worksheets._fields["link_3_ids"], worksheets)
    worksheets.flush(["link_3_ids"], worksheets)
    _logger.info(
        "Control Risk: filled Significant Account links of %s worksheet(s).",
        len(worksheets),
    )

# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
#
# Migration: 14.0.1.12.0 -> 14.0.1.12.1
#
# Changes: the Inherent Risk - Financial Statement Level text of the Audit
#          Planning Memorandum now takes the conclusion of its source
#          worksheet instead of its review notes. Memorandums saved before
#          this change hold the review notes, so the field is recomputed
#          once for the memorandums that follow their sources.

import logging

from openupgradelib import openupgrade

_logger = logging.getLogger(__name__)

MODEL = "general_audit_ws_fbbe0f8"
FIELD = "inherent_finance_review"


@openupgrade.migrate()
def migrate(env, version):
    """Recompute the inherent risk conclusion of draft and open memorandums.

    Memorandums in any other state are snapshots and are left untouched.

    :param env: the migration environment
    :param version: the version being migrated to (unused)
    :return: nothing; the recomputed values are flushed to the database
    """
    Worksheet = env[MODEL].with_context(active_test=False)
    records = Worksheet.search([("state", "in", Worksheet._get_following_states())])
    env.add_to_compute(Worksheet._fields[FIELD], records)
    Worksheet.flush([FIELD])
    _logger.info("%s: recomputed %s on %d memorandums", MODEL, FIELD, len(records))

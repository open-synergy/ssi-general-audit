# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl-3.0-standalone.html).

from openupgradelib import openupgrade

_TABLE = "general_audit_ws_f5a3cee_permanent"
_COLUMN = "date_follows_files"


@openupgrade.migrate()
def migrate(env, version):
    """Create the column that tells where a Permanent File date comes from.

    The column is computed together with the date.  When the ORM creates it,
    every date is computed again and filled dates would be overwritten, so it
    is created empty here.  The post-migration script fills it.  On a
    database without the Permanent File table there is no date to keep.

    :param env: the migration environment
    :param str version: version being migrated to (unused)
    """
    cr = env.cr
    if not openupgrade.table_exists(cr, _TABLE):
        return
    if openupgrade.column_exists(cr, _TABLE, _COLUMN):
        return
    openupgrade.logged_query(
        cr,
        "ALTER TABLE general_audit_ws_f5a3cee_permanent "
        "ADD COLUMN date_follows_files boolean",
    )

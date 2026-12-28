# -*- coding: utf-8 -*-
"""The mod boundaries, enforced.

`tools/mods.py` says which mod owns each file. This reads every import
in the tree and fails when one crosses a boundary it may not: a mod
reaching into another mod, or the core reaching into any of them.

Direction is the whole rule. A mod may take anything from the core, which
is why the core is the condition of installing a mod at all. The core may
take nothing from a mod, because a core that needs one is not a core: it
would ship an archive that does not work on its own and every mod's zip
would carry a dependency nobody declared.

Mods may not see each other either, and that is the rule the split is
really about. A player installs Ratings without Twitch, so a deferred import
of `twitch_panel` from a ratings module is not a style question: it is an
ImportError on a machine that does not have that archive, caught and retried
forever by exactly the kind of silent loop `checks/imports.py` was written
for.

The crossings that exist today are declared in `DEBTS`, and this asserts that
list exactly: a new crossing fails the build, and so does a debt that has
been paid and not deleted.

Split across submodules so no one file runs long:
  - `crossings`  -- every file of the package belongs to a mod, and no
    import crosses a boundary it may not.
  - `installing` -- a mod installs and comes off on its own, the core runs
    with no mod module on disk, and a stale archive is named not dropped.
  - `shipping`   -- what a shipped package names and carries: its asset
    paths, the entry it ships, and its Russian hub listing.
"""
from __future__ import absolute_import

from checks.boundaries.crossings import check_products
from checks.boundaries.installing import (
    check_a_stale_archive_is_named_not_dropped_in_silence,
    check_core_alone,
    check_one_product)
from checks.boundaries.shipping import (check_package_assets,
                                        check_product_entry,
                                        check_shipped_mods_have_a_russian_listing)

__all__ = [
    'check_products',
    'check_one_product',
    'check_core_alone',
    'check_package_assets',
    'check_product_entry',
    'check_a_stale_archive_is_named_not_dropped_in_silence',
    'check_shipped_mods_have_a_russian_listing',
]

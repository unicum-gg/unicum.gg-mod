# -*- coding: utf-8 -*-
"""The 'remember me' box, owned by the mod and registered with the core."""
from __future__ import absolute_import

import os

from checks.common import check


def check_account_settings(workdir):
    """The 'remember me' box, owned by the mod and registered with the core.

    The core carries no accounts default now: the section validates the key,
    keeps the old `accounts.remember` nest so a file written before the split
    still reads, and the window draws the box only when the section is
    registered. The selector and the capture read the key straight from the
    store (`_settings` above stands in for that); this proves the section that
    feeds it.
    """
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings, validate
    from unicum.core.settings_window.codec import from_window, to_window
    from unicum.core.settings_window.native import native_page
    from unicum.accounts.settings import SECTION, VAR

    check('the core on its own knows nothing of the accounts key',
          'accounts' not in validate({}))
    check('the box starts off, keeping the old nested key',
          SECTION.defaults() == {'accounts': {'remember': False}}
          and SECTION.validate({'accounts': {'remember': True}}) == {'accounts': {'remember': True}}
          and SECTION.validate({'accounts': {'remember': 'yes'}}) == {'accounts': {'remember': False}}
          and SECTION.validate({}) == {'accounts': {'remember': False}})

    store = os.path.join(workdir, 'account-settings', 'settings.json')
    settings = Settings(Session(generation=0), store=store)
    settings.add_section(SECTION)
    check('registering the section brings the key into the store at its default',
          settings['accounts'] == {'remember': False})
    sections = settings.sections()

    settings.update({'accounts': {'remember': True}})
    window = to_window(settings.values(), sections=sections)
    check('the box goes to the window and reads back',
          window[VAR] is True
          and from_window({VAR: True}, sections=sections) == {'accounts': {'remember': True}}
          and from_window({VAR: 'x'}, sections=sections) == {})

    def tabs(page):
        return [line.split(u'\t')[1] for line in page.split(u'\n') if line.startswith(u'tab\t')]

    mine = native_page(settings.values(), installed={'core', 'accounts'}, sections=sections)
    check('the native tab draws an Accounts sub-tab with the box, with that archive',
          u'Accounts' in tabs(mine)
          and any(line.startswith(u'checkbox\t%s\t' % VAR) for line in mine.split(u'\n')))
    without = native_page(settings.values(), installed={'core', 'statistics'}, sections=sections)
    check('and nothing of it for a player without the archive',
          u'Accounts' not in tabs(without)
          and not any(line.startswith(u'checkbox\t%s\t' % VAR) for line in without.split(u'\n')))

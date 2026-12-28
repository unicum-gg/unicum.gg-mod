# -*- coding: utf-8 -*-
"""The account selector's one setting, owned by the mod.

Registered with the core when the mod installs, so the core carries nothing of
the selector's choice. See `unicum/reload/settings.py` for the section shape;
this one is a single checkbox, and it keeps the old `accounts.remember` nest in
settings.json rather than a flat key, so a file written before the split still
reads. The mod reads the value itself, through `settings['accounts']`
(selector.py, capture.py); nothing of it is left in the core.
"""
from __future__ import absolute_import

from unicum.core import manifest

_MANIFEST = manifest.beside(__file__)
KEY = _MANIFEST['key']
LINKAGE = _MANIFEST['mod_id']
TITLE = u'unicum.gg [%s]' % _MANIFEST['label']

#: The window variable, and the label beside it.
VAR = 'rememberAccounts'
LABEL = 'Remember the accounts I sign in with'

#: OFF by default (see `defaults`): this is the one box in the window that
#: turns on the keeping of a sign-in credential, so the tooltip says what is
#: kept, where, and what turning it off does.
_TOOLTIP = (
    '{HEADER}' + LABEL + '{/HEADER}{BODY}Puts a second dropdown under the server on the '
    'login screen, listing the accounts this computer has signed in with, so switching between '
    'them is a choice instead of a password. What is kept per account is the relogin ticket the '
    'game itself issues to "remember me" -- never your password -- in a file only your Windows '
    'account can read. Turning this off again deletes that file rather than merely stopping new '
    'entries.{/BODY}')


def _bool(value, default):
    return value if isinstance(value, bool) else default


class _Accounts(object):
    KEY = KEY
    LINKAGE = LINKAGE
    TITLE = TITLE

    def defaults(self):
        return {'accounts': {'remember': False}}

    def validate(self, raw):
        got = raw.get('accounts') if isinstance(raw.get('accounts'), dict) else {}
        return {'accounts': {'remember': _bool(got.get('remember'), False)}}

    def to_window(self, values, window, data=None):
        window[VAR] = values['accounts']['remember']

    def from_window(self, raw, data=None):
        if isinstance(raw.get(VAR), bool):
            return {'accounts': {'remember': raw[VAR]}}
        return {}

    def page(self, ctx, data=None):
        # Its own section rather than a line under General, because what it
        # turns on is the keeping of a credential and that deserves to be read,
        # not skimmed past. The login form itself is the client's and no place
        # to put an offer, so this box is the offer.
        return [ctx['heading'](u'Login screen'),
                ctx['checkbox'](LABEL, VAR, _TOOLTIP)]

    def native(self, ctx, data=None):
        ctx['tab'](u'Accounts')
        ctx['group'](0, u'Login screen')
        ctx['checkbox'](LABEL, VAR)


SECTION = _Accounts()

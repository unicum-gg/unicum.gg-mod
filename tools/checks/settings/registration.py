# -*- coding: utf-8 -*-
"""Registering the settings page with the API, the third-party page following
the installed products, and the announcer's first-run default."""
from __future__ import absolute_import

import os

from checks.common import check


def check_settings_registration(workdir):
    """Registering the page with the API, and what it tells it about the site's own boxes.

    Nothing reached `install` before this one: modsSettingsApi is not among
    the fake client modules, so the window returned early and the whole
    registration path went untested. A field added to the state tuple's two
    readers and not to its seed took the mod down at every start with the
    suite green, and two of the three values handed to the API were left at
    their defaults, which the API hands back as the player's choice.
    """
    import sys
    import types
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings
    from unicum.core.settings_window import window as window_module
    from unicum.core.settings_window.labels import HIDE_BATTLES_VAR, HIDE_VAR, LINKAGE

    class FakeApi(object):
        """The surface the window uses, and what it was handed."""

        def __init__(self):
            self.templates = []
            self.pushed = []

        def setModTemplate(self, linkage, template, on_window, on_button):
            self.templates.append(template)

        def updateModSettings(self, linkage, values):
            self.pushed.append(values)

    class FakeLink(object):
        """An account that has hidden both, which is what the bugs needed to show."""

        secret = 's' * 64
        name = 'Someone'
        twitch = 'ready'
        supporter = True
        card_hidden = False

        def __init__(self):
            self.loadouts_hidden = True
            self.battles_hidden = True
            self.asked = []

        def hide_loadouts(self, hidden, done=None):
            self.asked.append(('loadouts', hidden))

        def hide_battles(self, hidden, done=None):
            self.asked.append(('battles', hidden))

    drawn = []

    def fake_template(values, card_shown=True,
                      supporter=False, loadouts_hidden=False, battles_hidden=None,
                      installed=None, title=u'unicum.gg',
                      uploads=None, sections=(), section_data=None):
        """Stands in for `page.template`, which needs the client's own builders."""
        drawn.append((loadouts_hidden, battles_hidden, installed, title))
        # A page with nothing in it registers nothing, so the stand-in has to
        # answer with something in it or the window would skip every entry.
        return {'linkage': LINKAGE, 'column1': [{'varName': 'x'}], 'column2': []}

    api, link = FakeApi(), FakeLink()
    module = types.ModuleType('gui.modsSettingsApi')
    module.g_modsSettingsApi = api
    held, held_template = sys.modules.get('gui.modsSettingsApi'), window_module.template
    sys.modules['gui.modsSettingsApi'] = module
    sys.modules['gui'].modsSettingsApi = module
    window_module.template = fake_template
    try:
        settings = Settings(Session(generation=0), store=os.path.join(workdir, 'registration.json'))
        page = window_module.SettingsWindow(Session(generation=0), settings, link)
        page.install()
        check('the window registers one entry per installed mod',
              len(api.templates) == len(api.pushed) and len(api.templates) >= 1)
        from unicum.core.settings_window.window import PRODUCT_ENTRIES
        check('and the sidebar names the one legacy entry, the sections joining it',
              [title for _key, _linkage, title in PRODUCT_ENTRIES]
              == [u'unicum.gg [Main]'])
        check('and draws it before the link has answered, as its seed says',
              drawn[-1][:2] == (False, None))

        page._check_state()
        check('a link that hides both draws both boxes ticked', drawn[-1][:2] == (True, True))
        # The page is told which mods are installed, so it leaves out the
        # settings of archives the player does not have, as the native tab does.
        check('and the page is told which mods are installed',
              drawn[-1][2] is None or isinstance(drawn[-1][2], set))
        # The API keeps its own copy of every value it is given and hands that
        # back as the player's choice, so what is pushed has to say the same as
        # what was drawn. Left at their defaults, the two hiding boxes went out
        # unticked, and the answer read as a player asking for what they had
        # hidden to be put back on their page.
        check('and tells the API about them what it drew',
              api.pushed[-1][HIDE_VAR] is True and api.pushed[-1][HIDE_BATTLES_VAR] is True)
        page._on_settings()
        check('a settings change keeps telling it the truth about them',
              api.pushed[-1][HIDE_VAR] is True and api.pushed[-1][HIDE_BATTLES_VAR] is True)
        # The harm itself, end to end.
        page._on_window(LINKAGE, api.pushed[-1])
        check('so what the API sends back unhides nothing', link.asked == [])
    finally:
        window_module.template = held_template
        if held is None:
            sys.modules.pop('gui.modsSettingsApi', None)
            delattr(sys.modules['gui'], 'modsSettingsApi')
        else:
            sys.modules['gui.modsSettingsApi'] = held


class _FakeTemplates(object):
    """The six builders `page.template` calls, answering dicts it can read back.

    The real ones come from izeberg's modsSettingsApi and are not here, which
    is why the registration check stubs `template` out entirely. That leaves
    the page itself unexercised, and the page is the thing a player opens: so
    this stands in for the builders instead, and lets the real page run.
    """

    @staticmethod
    def createLabel(text, tooltip=None):
        return {'type': 'Label', 'text': text}

    @staticmethod
    def createEmpty(height=0):
        return {'type': 'Empty'}

    @staticmethod
    def createButton(width=0, height=0, text=u''):
        return {'type': 'Button', 'text': text}

    @staticmethod
    def createCheckbox(label, var, value, tooltip=None):
        return {'type': 'CheckBox', 'text': label, 'varName': var, 'value': value}

    @staticmethod
    def createDropdown(label, var, options, value, tooltip=None, width=0):
        return {'type': 'Dropdown', 'text': label, 'varName': var, 'options': options}

    @staticmethod
    def createNumericStepper(label, var, value, low, high, step):
        return {'type': 'NumericStepper', 'text': label, 'varName': var}


def check_api_page_follows_products():
    """The page another author's window draws leaves out the archives absent.

    The same promise as the native tab, on the other of the two settings
    surfaces. It is checked by running the real page against stand-in builders
    rather than by stubbing the page away, because the bug this catches is
    inside it: a player with the core and the reload announcer was shown every
    rating option in the mod and a Twitch section with no chat behind it.
    """
    import sys
    import types
    from unicum.core.settings_window.page import template
    from unicum.core.settings import validate

    module = types.ModuleType('gui.modsSettingsApi')
    module.templates = _FakeTemplates
    held = sys.modules.get('gui.modsSettingsApi')
    sys.modules['gui.modsSettingsApi'] = module
    try:
        from unicum.core.settings_window.native import native_page
        from unicum.statistics.settings import SECTION as statistics_section
        from unicum.twitch.settings import SECTION as twitch_section
        # Every mod owns its settings as a section now, Statistics included:
        # register the two that stand for the rest here, so both windows draw
        # them and the gating that leaves an absent archive out is exercised.
        sections = (statistics_section, twitch_section)
        values = validate({}, sections)
        whole = template(values, sections=sections)
        bare = template(values, installed={'core'}, sections=sections)

        def vars_of(page):
            # Headings and spacers carry no varName; only settings do.
            return set(item['varName'] for column in ('column1', 'column2')
                       for item in page[column]
                       if isinstance(item, dict) and item.get('varName'))

        every, few = vars_of(whole), vars_of(bare)
        check('the third-party page draws every installed mod when told nothing',
              {'metric', 'twitchPanel', 'tankButton'} <= every)
        check('and only the core when it is told only the core',
              'tankButton' in few and 'accountCard' in few
              and not ({'metric', 'window', 'maxFlags', 'twitchPanel'} & few))
        check('and the page is smaller for it, not merely reordered',
              len(few) < len(every))

        def tab_vars(page):
            found = set()
            for line in page.split(u'\n'):
                parts = line.split(u'\t')
                if parts[0] in (u'checkbox', u'dropdown', u'button'):
                    found.add(parts[1])
            return found

        # Each mod's own settings have to be reachable with THAT archive and
        # the core, which is what a player who bought one mod has, and no mod's
        # page may carry another's. Ownership is written down here because
        # nothing else knows it: a variable name does not say which code reads
        # it, and both renderers would happily draw a line for a mod that is
        # not there. Both are sections now; the gating has to hold for each.
        owned = {
            'statistics': {'metric', 'window', 'maxFlags', 'altOnlyPanel'},
            'twitch': {'twitchPanel', 'twitchBattleChat', 'twitchPanelText', 'twitchBattleText'},
        }
        for key in sorted(owned):
            page = template(values, installed={'core', key}, sections=sections)
            tab = native_page(values, installed={'core', key}, sections=sections)
            check('the %s settings are reachable with that archive and the core alone' % key,
                  owned[key] <= vars_of(page) and owned[key] <= tab_vars(tab))
            others = set().union(*[owned[other] for other in owned if other != key])
            check('while the %s page carries nothing another mod owns' % key,
                  not (others & vars_of(page)) and not (others & tab_vars(tab)))
        # The two windows are written separately and drift. What must hold is
        # that a player reaches the SAME settings either way, so the whole page
        # and the whole tab name the same variables.
        check('both windows reach the same settings, taken together',
              vars_of(whole) == tab_vars(native_page(values, sections=sections)))
    finally:
        if held is None:
            sys.modules.pop('gui.modsSettingsApi', None)
        else:
            sys.modules['gui.modsSettingsApi'] = held


def check_announcing_starts_on_only_when_the_mod_is_alone():
    """The announcer starts on when downloaded alone, off inside the pack.

    Downloaded from its own hub page it is what the player came for; inside
    the pack it is one surface among several, and nobody asked for their team
    chat to be written in. One archive serves both, so the value cannot live
    in `defaults.py` and is chosen on the first run that has no choice on
    disk.

    What makes it safe to choose is `never_set`: a player who turns
    announcing off writes "off", which reads exactly like the pack's default,
    so a mod that looked at the VALUE would undo them at every start.
    """
    from unicum.reload import first_default

    class Settings(object):
        def __init__(self, raw):
            self._raw = raw
            self.written = []

        def never_set(self, name):
            return name not in self._raw

        def update(self, changes):
            self.written.append(changes)
            self._raw.update(changes)

    def run(raw, installed):
        settings = Settings(dict(raw))
        first_default.choose(settings, lambda seconds, call: call(),
                             installed=lambda: set(installed))
        return settings

    alone = run({}, ['core', 'reload'])
    check('installed on its own, announcing starts at every gun',
          alone.written == [{'autoReload': 'all'}])

    pack = run({}, ['core', 'reload', 'statistics', 'minimap'])
    check('installed in the pack, it starts off',
          pack.written == [{'autoReload': 'off'}])

    # The one that matters: a player who turned it off has written the pack's
    # own value, and must not be overruled on the next start.
    chosen = run({'autoReload': 'off'}, ['core', 'reload'])
    check('a player who turned it off is left alone, even installed on its own',
          chosen.written == [])

    kept = run({'autoReload': 'all'}, ['core', 'reload', 'statistics'])
    check('and so is a player who turned it on inside the pack',
          kept.written == [])

    # A later start must not choose again: writing the value is what stops it.
    twice = Settings({})
    for _ in range(2):
        first_default.choose(twice, lambda seconds, call: call(),
                             installed=lambda: {'core', 'reload'})
    check('it chooses once, and the second start finds the key there',
          twice.written == [{'autoReload': 'all'}])

    check('the two values it chooses between are the real setting\'s',
          (first_default.ALONE, first_default.WITH_OTHERS) == ('all', 'off')
          and first_default.SETTING == 'autoReload')

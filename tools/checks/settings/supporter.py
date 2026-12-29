# -*- coding: utf-8 -*-
"""The gated loadouts box: the unlock dialog, and the redraw that un-ticks it.

Hiding your loadouts from your page needs an active supporter subscription. A
non-supporter who ticks the box is answered, not obeyed: a dialog says why and
offers the one button that unlocks the feature, and the box snaps back where
the site holds it. Split out of `window` so neither file runs past the four
hundred lines a module is kept under.
"""
from __future__ import absolute_import

from checks.common import check


def check_a_non_supporter_who_ticks_hide_loadouts_is_offered_the_unlock(workdir):
    """A non-supporter who ticks Hide my loadouts is answered, not obeyed.

    The box is gated on an active supporter subscription. A non-supporter who
    ticks it must: save nothing, be shown the dialog that says why, with a
    button that unlocks the feature -- and only that button opening the page,
    because the game's own ConfirmDialogButtons gives both buttons the SUBMIT
    id, which is what once opened the page on Close too -- and the box must
    snap back, because the site holds it where it already held it, so the
    modsSettingsApi window would otherwise keep the tick it drew.

    The client's dialog modules are not among the fake client's, so they are
    stood in for here: enough of DialogsInterface and the dialogs package to
    capture the dialog and run its callback the way SimpleDialog does (True
    for the SUBMIT id alone, SimpleDialog._callHandler).
    """
    import os
    import sys
    import types
    from unicum.core import tank_button
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings
    from unicum.core.settings_window import codec, labels
    from unicum.core.settings_window import window as window_module
    from unicum.core.settings_window.labels import HIDE_VAR, LINKAGE

    class _ButtonID(object):
        SUBMIT = 'submit'
        CLOSE = 'close'

    class _InfoDialogButtons(object):
        """The single-CLOSE-button class the real one subclasses."""

        def __init__(self, close):
            self._close = close

        def getLabels(self):
            return [{'id': _ButtonID.CLOSE, 'label': self._close, 'focused': True}]

    class _SimpleDialogMeta(object):
        def __init__(self, title, message, buttons):
            self.title, self.message, self.buttons = title, message, buttons

        def getButtonLabels(self):
            return self.buttons.getLabels()

    shown = {}

    class _DialogsInterface(object):
        @staticmethod
        def showDialog(meta, callback):
            shown['meta'] = meta
            shown['callback'] = callback

    class FakeApi(object):
        def __init__(self):
            self.templates = []
            self.pushed = []

        def setModTemplate(self, linkage, template, on_window, on_button):
            self.templates.append(template)

        def updateModSettings(self, linkage, values):
            self.pushed.append(values)

    class FakeLink(object):
        secret = 's' * 64
        name = 'Someone'
        twitch = 'ready'
        supporter = False  # the whole point: not a supporter
        card_hidden = False

        def __init__(self):
            self.loadouts_hidden = False
            self.battles_hidden = False
            self.asked = []

        def hide_loadouts(self, hidden, done=None):
            self.asked.append(('loadouts', hidden))

        def hide_battles(self, hidden, done=None):
            self.asked.append(('battles', hidden))

    def fake_template(values, card_shown=True, supporter=False, loadouts_hidden=False,
                      battles_hidden=None, installed=None, title=u'unicum.gg',
                      uploads=None, sections=(), section_data=None):
        return {'linkage': LINKAGE, 'column1': [{'varName': 'x'}], 'column2': []}

    gui = sys.modules['gui']
    view = sys.modules['gui.Scaleform.daapi.view']
    dialogs = types.ModuleType('gui.Scaleform.daapi.view.dialogs')
    dialogs.DIALOG_BUTTON_ID = _ButtonID
    dialogs.InfoDialogButtons = _InfoDialogButtons
    dialogs.SimpleDialogMeta = _SimpleDialogMeta
    api_module = types.ModuleType('gui.modsSettingsApi')
    api = FakeApi()
    api_module.g_modsSettingsApi = api

    opened = []
    held = {
        'dialogs': sys.modules.get('gui.Scaleform.daapi.view.dialogs'),
        'dialogs_attr': getattr(view, 'dialogs', None),
        'dialogsinterface': getattr(gui, 'DialogsInterface', None),
        'api_mod': sys.modules.get('gui.modsSettingsApi'),
        'api_attr': getattr(gui, 'modsSettingsApi', None),
        'template': window_module.template,
        'open_url': tank_button.open_url,
        'live': list(window_module._LIVE),
    }
    sys.modules['gui.Scaleform.daapi.view.dialogs'] = dialogs
    view.dialogs = dialogs
    gui.DialogsInterface = _DialogsInterface
    sys.modules['gui.modsSettingsApi'] = api_module
    gui.modsSettingsApi = api_module
    window_module.template = fake_template
    tank_button.open_url = lambda url: opened.append(url)
    # Kept in variables so the finally can close them: a Settings schedules a
    # repeating check on its session (settings/store.py), and a window its own
    # on its session, so a session left open leaves a callback queued on the
    # shared fake engine for every later check to trip over.
    settings_session = Session(generation=0)
    window_session = Session(generation=0)
    try:
        link = FakeLink()
        settings = Settings(settings_session, store=os.path.join(workdir, 'refusal.json'))
        win = window_module.SettingsWindow(window_session, settings, link)
        win.install()
        before = len(api.pushed)

        # The player ticks Hide my loadouts. apply_window is the reader both
        # settings surfaces call with what came back.
        codec.apply_window({HIDE_VAR: True}, settings, link)

        check('a non-supporter ticking the box saves nothing',
              ('loadouts', True) not in link.asked)
        check('and is shown the supporter dialog', 'meta' in shown)
        buttons = shown.get('meta').getButtonLabels() if 'meta' in shown else []
        submit = [b for b in buttons if b['id'] == _ButtonID.SUBMIT]
        close = [b for b in buttons if b['id'] == _ButtonID.CLOSE]
        check('the dialog has one unlock button and one close, with distinct ids',
              len(buttons) == 2 and len(submit) == 1 and len(close) == 1
              and submit[0]['label'] == labels.SUPPORTER_BUTTON)
        # SimpleDialog hands the callback True for the SUBMIT id alone.
        shown['callback'](False)
        check('closing the dialog, or its cross, opens nothing', opened == [])
        shown['callback'](True)
        check('the unlock button opens the supporter page, and only it',
              opened == [labels.SUPPORT_URL])
        # The modsSettingsApi window keeps its own copy of every value and
        # draws the box from it, so the truth has to be pushed back or the
        # tick stays. `_check_state` does not catch it: nothing it watches
        # moved. `apply_window` tells the window to repaint, which re-pushes.
        check('and the box is pushed back unticked on the window',
              len(api.pushed) > before and api.pushed[-1][HIDE_VAR] is False)
    finally:
        try:
            window_session.close()
            settings_session.close()
        except Exception:
            pass
        window_module.template = held['template']
        tank_button.open_url = held['open_url']
        del window_module._LIVE[:]
        window_module._LIVE.extend(held['live'])
        if held['dialogs'] is None:
            sys.modules.pop('gui.Scaleform.daapi.view.dialogs', None)
        else:
            sys.modules['gui.Scaleform.daapi.view.dialogs'] = held['dialogs']
        if held['dialogs_attr'] is None:
            if hasattr(view, 'dialogs'):
                delattr(view, 'dialogs')
        else:
            view.dialogs = held['dialogs_attr']
        if held['dialogsinterface'] is None:
            if hasattr(gui, 'DialogsInterface'):
                delattr(gui, 'DialogsInterface')
        else:
            gui.DialogsInterface = held['dialogsinterface']
        if held['api_mod'] is None:
            sys.modules.pop('gui.modsSettingsApi', None)
        else:
            sys.modules['gui.modsSettingsApi'] = held['api_mod']
        if held['api_attr'] is None:
            if hasattr(gui, 'modsSettingsApi'):
                delattr(gui, 'modsSettingsApi')
        else:
            gui.modsSettingsApi = held['api_attr']


def check_the_settings_tab_forces_a_redraw_after_a_refusal(workdir):
    """The game's own settings tab snaps a refused box back, past the AS3 dedupe.

    SettingsTab.page (AS3) ignores a page equal to the last it was handed, and
    the page the site holds after a refusal is the one it always held, so the
    text would read identical and the ticked box would stay. `repaint` bumps a
    revision that rides at the head of the page as a line the tab's parser
    skips, since it sits before the first `tab`. This checks the line is
    there, sits first, changes on repaint so the text is no longer identical,
    and leaves everything the tab actually draws untouched.
    """
    import os
    from unicum.core import settings_tab
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings

    class FakeLink(object):
        # No secret, so the page is drawn for an unlinked client: that keeps
        # `_page` off the per-account uploads read, which is not what this is
        # about. native_page is stood in for anyway.
        secret = None
        supporter = False
        card_hidden = False
        loadouts_hidden = False
        battles_hidden = False

    # Kept in variables so the finally can close them: a Settings schedules a
    # repeating check on its session, which would otherwise outlive the check.
    settings_session = Session(generation=0)
    tab_session = Session(generation=0)
    settings = Settings(settings_session, store=os.path.join(workdir, 'revision.json'))
    tab = settings_tab.SettingsTab(tab_session, settings, FakeLink())

    held_native = settings_tab.native.native_page
    held_live = list(settings_tab._LIVE)
    settings_tab.native.native_page = (
        lambda *a, **k: u'tab\tMain\ncheckbox\thideLoadouts\tHide my loadouts\t0')
    del settings_tab._LIVE[:]
    settings_tab._LIVE.append(tab)
    try:
        first = tab._page()
        lines = first.split(u'\n')
        check('the tab page opens with a revision line the AS3 parser skips',
              lines[0] == u'rev\t0' and lines[1] == u'tab\tMain')
        body = u'\n'.join(lines[1:])
        settings_tab.repaint()
        after = tab._page()
        check('repaint bumps the revision, so the page is no longer identical',
              after != first and after.split(u'\n')[0] == u'rev\t1')
        check('and changes nothing the tab actually draws',
              u'\n'.join(after.split(u'\n')[1:]) == body)
    finally:
        settings_tab.native.native_page = held_native
        del settings_tab._LIVE[:]
        settings_tab._LIVE.extend(held_live)
        try:
            tab_session.close()
            settings_session.close()
        except Exception:
            pass

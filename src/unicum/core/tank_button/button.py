"""The button itself, where the client draws it.

A Gameface view and its model, plus the icons, which travel as data URIs
because a file added to a folder the client did not have at startup is not
served.
"""
from __future__ import absolute_import

import base64
import functools
import json
import logging
import os
import weakref
import zlib

from frameworks.wulf import ViewModel
from gui.impl.lobby.hangar.presenters.vehicle_menu_presenter import VehicleMenuPresenter
from gui.impl.pub.view_component import ViewComponent
from unicum.core import config, resources
from unicum.core.layouts import layout_id
from unicum.core.tank_button.sharing import compose, on_item

_logger = logging.getLogger('unicum.core.tank_button.button')

FEATURE = 'UnicumTankButton'
# Where client 2.4.1.0 publishes the same layout, from
# res/gui/gen_resources/unicum.json. See unicum/layouts.py.
LAYOUT = 'R.mods.unicum.TankButton.views.UnicumTankButton'
_MODULE = 'coui://gui/gameface/mods/unicum/TankButton/TankButton.js'

# What a script asks for its images by. Both are replaced with the same
# dictionary: every registered folder merged, keyed by file name. The two
# marks are kept because the scripts that read them are, and no two icons
# across the hangar share a name.
_ICONS_MARK = '__MENU_ICONS__'
_PANEL_ICONS_MARK = '__PANEL_ICONS__'
_CHECK_SECONDS = 1.0

#: What each mod puts into the hangar, in the order it registered.
#:
#: The hangar takes ONE script and ONE stylesheet, so they are composed from
#: whatever is installed. This was six constants naming the tank menu, the
#: account card and the Twitch panel, which is why the core still named a
#: mod, and why `web/` had to stay at the package root while every mod
#: moved into a folder of its own. A mod registers its own paths now, and
#: an archive that is not installed registers nothing.
_assets = []


def follow_assets(name, script, style, icons=None):
    """Put one mod's script, style and images into the hangar.

    Paths are package-relative, as `resources.py` takes them, so each mod
    names files inside its own folder. Registering the same name twice
    replaces it, which is what a reload does.

    `style` is one stylesheet path, or several in a tuple when one file would
    run past the 400-line limit: they are read and concatenated in the order
    given, so splitting a sheet in two and listing the halves changes nothing.
    """
    sheets = (style,) if isinstance(style, basestring) else tuple(style)
    entry = (name, script, sheets, icons)
    for i, (known, _s, _t, _i) in enumerate(_assets):
        if known == name:
            _assets[i] = entry
            return
    _assets.append(entry)


def asset_sources(only=None):
    """Every file the hangar's code is made of, to tell when one changed."""
    paths = []
    for name, script, sheets, icons in _assets:
        if only is not None and name != only:
            continue
        paths += [script] + list(sheets) + (_pngs(icons) if icons else [])
    return paths


def _icon_uris():
    """Every registered image, keyed by its name, as data URIs.

    One dictionary for the whole hangar rather than one per mod: the
    account card draws three images out of the folder the Twitch panel also
    reads, and `close` is drawn by both. Split per mod, the panel would
    lose the one it shares.
    """
    paths = []
    for _name, _script, _sheets, icons in _assets:
        if icons:
            paths += _pngs(icons)
    return json.dumps(_data_uris(paths))


def asset_code(only=None):
    """(script, style) for the hangar, or for one mod alone."""
    uris = _icon_uris()
    parts, styles = [], []
    for name, script, sheets, icons in _assets:
        if only is not None and name != only:
            continue
        text = _read(script)
        if text:
            parts.append((name, text.replace(_ICONS_MARK, uris).replace(_PANEL_ICONS_MARK, uris)))
        for path in sheets:
            sheet = _read(path)
            if sheet:
                styles.append(sheet)
    return compose(parts), u'\n'.join(styles)

# Where live button models are kept across reloads of this package.
_REGISTRY = '_unicumTankButtonModels'

# The command's arguments are the eval's locals: {'item': ..., 'text': ...}.
_ON_ITEM = functools.partial(
    eval, "__import__('unicum.core.tank_button', None, None, ['on_item']).on_item(locals())", {})

# Property indexes; gf_mod_inject adds ModInjectModel first.
_ENABLED = 1
_REVISION = 2
_SCRIPT_TEXT = 3
_STYLE_TEXT = 4
_TWITCH = 5

#: What each contributor last handed over, merged into the one blob the
#: hangar reads. The hangar has a single state property, and it used to be
#: written straight from the Twitch panel -- which is how the account card,
#: a core surface, came to live inside the Twitch mod and vanish with it.
_parts = {}

#: The models each merged blob has already reached, so a tick that changes
#: nothing costs one comparison rather than a property write per model.
_pushed = weakref.WeakKeyDictionary()


def set_state(name, part):
    """Put one contributor's share of the hangar's state on every model.

    `part` is merged at the top level, so a contributor owns the keys it
    names and nothing else: the account card owns `account`, the Twitch panel
    owns the rest.

    An unchanged part is NOT a reason to stop here, and that cost an hour: the
    account card publishes once as it installs, before the hangar exists, so
    the part was remembered with nobody to give it to and every tick after
    found it unchanged and did nothing. The card drew its shell and never got
    its account. What makes a repeat cheap is `_pushed`, which is per MODEL,
    so a model that appears later still gets the state.
    """
    _parts[name] = part
    merged = {}
    for share in _parts.values():
        merged.update(share)
    text = json.dumps(merged)
    for model in live_models():
        if _pushed.get(model) == text:
            continue
        if set_twitch(model, text):
            _pushed[model] = text


#: Who answers the messages the hangar sends back, by the prefix of the item.
#:
#: A registry rather than a branch, so the core names no mod: the Twitch
#: panel registers `twitch`, the account card registers `account`, and a
#: player without one of those archives simply has no handler for it.
_handlers = {}


def follow_items(prefix, handler):
    """Answer the hangar's messages whose item starts with `prefix`."""
    _handlers[prefix] = handler


def item_handler(item):
    """The handler for one message, or None when nothing claims it."""
    for prefix, handler in _handlers.items():
        if item.startswith(prefix):
            return handler
    return None


def set_twitch(model, text):
    """Hand the hangar its state; False on a model older than the property."""
    try:
        model._setString(_TWITCH, text)
        return True
    except Exception:
        _logger.debug('a loader model without the twitch property', exc_info=True)
        return False

def live_models():
    """The loader models on screen, including those made by an earlier load of this package."""
    models = getattr(VehicleMenuPresenter, _REGISTRY, None)
    return list(models) if models is not None else []



class TankButtonModel(ViewModel):
    __slots__ = ('onItemClick', )

    def __init__(self, properties=6, commands=1):
        super(TankButtonModel, self).__init__(properties=properties, commands=commands)

    def _initialize(self):
        super(TankButtonModel, self)._initialize()
        from openwg_gameface import gf_mod_inject
        gf_mod_inject(self, FEATURE, modules=[_MODULE])
        self._addBoolProperty('enabled', True)
        self._addNumberProperty('revision', 0)
        self._addStringProperty('script', '')
        self._addStringProperty('style', '')
        self._addStringProperty('twitch', '')
        self.onItemClick = self._addCommand('onItemClick')

class TankButton(object):

    def __init__(self, session, settings):
        self._session = session
        self._settings = settings
        self._stamps = None
        self._revision = 0
        self._script = self._style = ''

    def install(self):
        follow_assets('tank menu', 'core/web/hangar/tank_menu.js',
                      'core/web/hangar/tank_menu.css', 'core/web/hangar/icons')
        try:
            import openwg_gameface  # the injector TankButtonModel needs
        except ImportError:
            _logger.info('openwg_gameface not installed, no tank page button')
            return
        self._layout = layout_id(LAYOUT)
        if self._layout is None:
            _logger.info('%s has no layout id in this client yet; there is a button after the next client start',
                         FEATURE)
            return
        self._session.patch(VehicleMenuPresenter, '_getChildComponents', self._wrap)
        self._settings.on_change(self._on_settings)
        self._check_sources()
        self._session.repeat(_CHECK_SECONDS, self._check_sources)
        _logger.info('installed in the hangar vehicle menu')

    @staticmethod
    def _models():
        models = getattr(VehicleMenuPresenter, _REGISTRY, None)
        if models is None:
            models = weakref.WeakSet()
            setattr(VehicleMenuPresenter, _REGISTRY, models)
        return models

    def _check_sources(self):
        """Put the hangar's code in every button when any part changes on disk.

        Every registered mod at once: a mod installed later, or a file
        edited in development, both land here.
        """
        # Inside a release every stamp is None, and the code is read once.
        stamps = tuple((path, resources.stamp(path)) for path in asset_sources())
        if stamps == self._stamps:
            return
        self._stamps = stamps
        self._script, self._style = asset_code()
        # From the content, not the files' times: the icons can change what
        # the script says while its own file stays untouched.
        self._revision = zlib.crc32((self._script + self._style).encode('utf-8')) & 0x3fffffff
        for model in list(self._models()):
            self._load_code(model)

    def _load_code(self, model):
        try:
            model._setString(_SCRIPT_TEXT, self._script)
            model._setString(_STYLE_TEXT, self._style)
            model._setNumber(_REVISION, self._revision)
        except Exception:
            _logger.exception('could not update a tank menu button')

    def _wrap(self, original):

        def _getChildComponents(presenter):
            children = original(presenter)
            try:
                children = dict(children)
                children[self._layout] = self._make_view
            except Exception:
                _logger.exception('could not add the tank menu button')
            return children

        return _getChildComponents

    def _make_view(self):
        view = ViewComponent(layoutID=self._layout, model=TankButtonModel)
        model = view.getViewModel()
        model._setBool(_ENABLED, self._settings.shows_tank_button())
        self._load_code(model)
        model.onItemClick += _ON_ITEM
        self._models().add(model)
        return view

    def _on_settings(self):
        shown = self._settings.shows_tank_button()
        for model in list(self._models()):
            try:
                model._setBool(_ENABLED, shown)
            except Exception:
                _logger.exception('could not update a tank page button')

def _pngs(folder):
    return ['%s/%s' % (folder, name) for name in resources.listdir(folder) if name.endswith('.png')]

def _read(path):
    data = resources.read(path)
    return data.decode('utf-8') if data is not None else u''

def _data_uris(paths):
    """{name: data URI} for the menu's own icons, inlined in its script."""
    uris = {}
    for path in paths:
        data = resources.read(path)
        if data is not None:
            uris[path.rsplit('/', 1)[-1][:-len('.png')]] = 'data:image/png;base64,' + base64.b64encode(data)
    return uris

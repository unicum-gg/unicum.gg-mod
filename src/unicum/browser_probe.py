# -*- coding: utf-8 -*-
"""TEMPORAIRE -- repond a une seule question, puis a retirer.

Le navigateur interne du client n'ouvre que les domaines que Wargaming liste
(`[WL] Set CEF whitelist:` dans game.log, neuf entrees, toutes a eux) et
refuse tout le reste. Mesure du 2026-12-08: la liste dynamique servie par
wgcg-<region>.wargaming.net/whitelist est VIDE, donc les neuf entrees sont le
`defaultWhitelist` des reglages serveur.

La question: quand il refuse, est-ce que le Python recoit quand meme l'URL
refusee, par quel canal, et AVEC sa query string.

Elle decide d'un design entier. Si l'URL arrive complete, la liaison de compte
peut se faire sans jamais quitter le client: tout le flux Wargaming se deroule
sur *.wargaming.net, qui est whiteliste, et le dernier saut vers unicum.gg est
refuse mais LU par le mod, qui porte lui-meme le resultat a notre API. Si elle
arrive tronquee de sa query, il n'y a rien a porter et le design est mort.

Deux canaux sont armes, parce qu'ils ne sont pas equivalents:

  filtre      BrowserController.addFilterHandler, appele AVANT la navigation
              (WebBrowser.filterNavigation). Le jeu de filtres est GLOBAL et
              partage avec le navigateur de la boutique et du portail de clan,
              donc ce handler rend toujours un BrowserFilterResult et ne
              regarde que notre marqueur.

  refus       WebBrowser.EventListener.onWhitelistMiss, appele PAR LE NATIF
              quand la liste a dit non. Il faut le prendre la: ses deux
              sorties publiques, __onLoadStart et __onLoadEnd, se gardent sur
              `url == self.__browser.url`, et une navigation refusee n'est
              jamais validee, donc __browser.url reste la page precedente et
              les deux gardes sont fausses. L'evenement public est jete.

N'envoie rien: l'URL testee est justement celle qui ne doit pas partir. Si
elle partait quand meme, elle tombe sur un chemin inexistant de notre API.
Ne patche rien de facon permanente: le patch delegue a l'original des que
l'URL n'est pas la notre, et il est retire a la fin.
"""
from __future__ import absolute_import

import logging

_logger = logging.getLogger('unicum.browser_probe')

#: Assez tard pour que le lobby existe: BigWorld.createBrowser() se fait dans
#: BrowserController.onLobbyInited, et avant ca load() leve une SoftException
#: ('Application can not be None') enveloppee par adisp.
_DELAY = 12.0

#: Et assez tard pour que le refus soit tombe.
_REPORT_AFTER = 8.0

#: La forme exacte du dernier saut du vrai flux, sur un chemin inexistant.
#: La query est le coeur de la mesure: c'est elle qui porterait l'attestation.
MARKER = 'unicum-probe-whitelist'
URL = ('https://unicum.gg/api/auth/callback/wargaming/PROBE'
       '?probe=%s&status=ok&account_id=554095149&openid.sig=AAAABBBBCCCC'
       % MARKER)

_seen = []


def _note(canal, detail):
    _seen.append((canal, detail))
    _logger.info('PROBE %s: %s', canal, detail)


def _describe(url):
    """Ce qu'on veut savoir de l'URL, sans la couper dans le journal."""
    if not isinstance(url, basestring):
        return 'pas une chaine: %r' % (url,)
    return ('len=%d  marqueur=%s  query=%s  sig=%s\n            URL=%s'
            % (len(url),
               MARKER in url,
               '?' in url,
               'openid.sig' in url,
               url))


def install(session):
    session.callback(_DELAY, lambda: _run(session))


def _run(session):
    try:
        import WebBrowser
        from gui.game_control.browser_filters import BrowserFilterResult
        from helpers import dependency
        from skeletons.gui.game_control import IBrowserController
    except Exception as exc:
        _logger.info('probe: imports indisponibles ici (%s)', exc)
        return

    controller = dependency.instance(IBrowserController)

    # --- canal 1: le filtre, avant la navigation -------------------------
    def filtre(url, tags):
        try:
            if isinstance(url, basestring) and MARKER in url:
                _note('filtre(avant navigation)', _describe(url))
                _note('filtre: tags', repr(tags))
        except Exception:
            _logger.exception('probe: le filtre a leve')
        # TOUJOURS un resultat, jamais None: ce jeu de filtres sert aussi la
        # boutique et le portail de clan.
        return BrowserFilterResult()

    # --- canal 2: le refus de la liste blanche, cote natif ---------------
    listener = WebBrowser.EventListener
    original = listener.onWhitelistMiss

    def patched(self, isMainFrame, failedURL, httpStatusCode=None):
        try:
            if isinstance(failedURL, basestring) and MARKER in failedURL:
                _note('onWhitelistMiss', 'isMainFrame=%r  http=%r\n            %s'
                      % (isMainFrame, httpStatusCode, _describe(failedURL)))
        except Exception:
            _logger.exception('probe: le patch a leve')
        # Tout le reste repart a l'original sans le savoir.
        return original(self, isMainFrame, failedURL, httpStatusCode)

    listener.onWhitelistMiss = patched
    controller.addFilterHandler(filtre)
    _logger.info('probe: les deux canaux sont armes, chargement de %s', URL)

    state = {'id': None}

    def loaded(browser_id):
        state['id'] = browser_id
        _note('load() a rendu', 'browserID=%r' % (browser_id,))
        # Et le canal public, pour confirmer qu'il est bien avale.
        try:
            browser = controller.getBrowser(browser_id)
            if browser is not None:
                browser.onLoadEnd += lambda *a: _note('onLoadEnd (public)', repr(a))
                browser.onLoadStart += lambda *a: _note('onLoadStart (public)', repr(a))
        except Exception:
            _logger.exception('probe: abonnement public impossible')

    try:
        # load() est @adisp_async: l'appeler ne lance rien et rend un caller,
        # qu'il faut appeler avec son callback. useBrowserWindow=False pour ne
        # rien dessiner devant le joueur, et pas de showCreateWaiting, qui
        # laisse un voile d'attente colle a l'ecran quand la creation echoue.
        controller.load(url=URL,
                        title='unicum probe',
                        showActionBtn=False,
                        showWaiting=False,
                        useBrowserWindow=False,
                        browserSize=(1006, 650))(callback=loaded)
    except Exception:
        _logger.exception('probe: load() a leve tout de suite')

    def report():
        try:
            controller.removeFilterHandler(filtre)
        except Exception:
            _logger.exception('probe: retrait du filtre impossible')
        listener.onWhitelistMiss = original
        if state['id'] is not None:
            try:
                controller.delBrowser(state['id'])
            except Exception:
                _logger.exception('probe: delBrowser impossible')
        _logger.info('PROBE ===== %d evenement(s) =====', len(_seen))
        for canal, detail in _seen:
            _logger.info('PROBE   %-26s %s', canal, detail)
        if not _seen:
            _logger.info('PROBE   aucun canal ne nous a rien dit: '
                         'le refus est muet cote Python')

    session.callback(_REPORT_AFTER, report)

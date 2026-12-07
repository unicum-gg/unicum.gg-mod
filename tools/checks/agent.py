"""Checks for how the mod names itself on the wire."""

from checks.common import check


def check_user_agent(bigworld):
    """Every request names the mod, its version and the client it runs in."""
    from unicum import VERSION
    from unicum.core import config
    from unicum.core.runtime import session as runtime
    from unicum.core.runtime.agent import user_agent
    from unicum.core.runtime.session import Session

    agent = user_agent()
    check('the mod names itself, its region and its version',
          agent.startswith('unicum.gg-mod/%s/%s (+https://unicum.gg)'
                           % (config.REGION, VERSION)))
    check('and the build of the client it runs in', agent.endswith(' WoT/2.4.0.0'))
    # A header value is one ASCII line or it is two headers.
    check('what goes in the header is one ASCII line',
          all(32 <= ord(letter) < 127 for letter in agent))

    answers = []

    def answered(response):
        answers.append(response)

    # Through the real engine, so this measures the whole path: what the mod
    # puts on the wire, and what the API answers a client that names itself.
    # The day the site's bot protection starts refusing this name, the suite
    # says so instead of every flag quietly going blank.
    session = Session(0)
    session.fetch('%s/api/ratings/scales' % config.API_BASE, answered)
    url, headers = bigworld.sent[-1]
    check('a request carries it', headers.get('User-Agent') == agent)
    bigworld.run_pending()
    check('and the API answers a client that names itself',
          bool(answers) and answers[0].responseCode == 200)
    session.close()

    sent = []

    class Recorder(object):
        """The engine, reduced to what it was handed."""

        @staticmethod
        def fetchURL(url, callback, headers, timeout, method, postData):
            sent.append(headers)

    engine, runtime.BigWorld = runtime.BigWorld, Recorder
    try:
        session = Session(0)
        mine = {'Authorization': 'Bearer secret'}
        session.fetch('https://example.invalid/', answered, headers=mine)
        session.fetch('https://example.invalid/', answered,
                      headers={'User-Agent': 'something of its own'})
        session.close()
    finally:
        runtime.BigWorld = engine

    check("a caller's own headers go out beside it",
          sent[0].get('Authorization') == 'Bearer secret'
          and sent[0].get('User-Agent') == agent)
    check("and the caller's own dict is left alone", 'User-Agent' not in mine)
    check('a caller that names itself keeps its name',
          sent[1].get('User-Agent') == 'something of its own')

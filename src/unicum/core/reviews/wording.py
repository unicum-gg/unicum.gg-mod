"""What the player is told, by what the site answered.

Pure, and apart from the panel for two reasons. The site distinguishes six
outcomes for a written opinion and four refusals, and a mod that collapsed them
into "sent" or "failed" would be claiming things the author cannot check: text
rejected weeks ago is not "with a moderator", and a vote refused for the
battle count is not a failure the player can retry. And because they are
sentences a player reads, they are worth testing without a client in the room.
"""
from __future__ import absolute_import

#: What became of the written half, as `POST .../rating` names it.
REVIEW_OUTCOMES = {
    'none': u'Your stars are counted.',
    'queued': u'Your stars are counted. Your review is with a moderator.',
    'published': u'Your stars are counted. Your review is already published.',
    'pending': u'Your stars are counted. Your review is still with a moderator.',
    'rejected': u'Your stars are counted. The review you wrote before was turned down.',
    'closed': u'Your stars are counted. Written reviews are closed right now, so the text was not kept.',
}

#: Why an account may not rate a tank, as the site's `block` names it.
BLOCKS = {
    'no_record': u'unicum.gg has no record of this account yet. It is being fetched; try again in a minute.',
    'never_played': u'This account has no battles in this tank on unicum.gg yet.',
    'too_few_battles': u'%(required)d battles in this tank are needed before an opinion counts.',
}


#: Why the site will not take this client's word for who it is, as the
#: `reason` beside a 401's `not_authenticated` names it. The vocabulary is
#: `accountProof`'s, shared by every `/api/game` route, so these are the
#: words the uploads are refused with too -- and each names something about
#: THIS client's own proof, which is the only kind of refusal a panel can
#: turn into an instruction.
LINK_REFUSALS = {
    'no_proof': u'Link this game to your unicum.gg account to rate a tank. The account card does it in one click.',
    'bearer_unknown': u'unicum.gg does not know this link any more -- it was probably revoked on the website. Link the game again from the account card.',
    'no_wargaming_account': u'Your unicum.gg account has no Wargaming account on it, so there is no record to sign an opinion with.',
}


#: Where a review this account already wrote stands, as the site's
#: `reviewStatus` names it. Only its author is ever shown this.
STATUSES = {
    'pending': u'The review you wrote is with a moderator.',
    'published': u'Your review is published.',
    'rejected': u'The review you wrote was turned down. Another one goes back to a moderator.',
}


def status(value):
    """The line for a review already written, or None when there is nothing to say."""
    return STATUSES.get(value)


def saved(payload):
    """The line for a vote the site took, whatever became of its text."""
    outcome = (payload or {}).get('review')
    return REVIEW_OUTCOMES.get(outcome, REVIEW_OUTCOMES['none'])


def blocked(block, required, battles=None):
    """Why this account cannot rate this tank yet, in one line."""
    text = BLOCKS.get(block)
    if text is None:
        return u'This account cannot rate this tank yet.'
    line = text % {'required': required or 0}
    if block == 'too_few_battles' and battles is not None:
        line = u'%s You have %d.' % (line, battles)
    return line


def refused(code, payload):
    """The line for a vote the site would not take.

    `code` is the HTTP status and `payload` whatever JSON came with it, which
    is where the site says which field it disliked. A status with no body is
    still answered, because the one thing a player must not be given is a
    button that appears to do nothing.
    """
    payload = payload or {}
    error = payload.get('error')
    if code is None:
        return unanswered_write()
    if error == 'not_eligible':
        return blocked(payload.get('block'), payload.get('required'), payload.get('battles'))
    if error == 'review_length':
        return u'A review has to be between %d and %d characters.' % (
            payload.get('min') or 0, payload.get('max') or 0)
    if error == 'rate_limited':
        return u'That is a lot of ratings at once. Wait a minute and send it again.'
    if error == 'not_authenticated':
        return relink(payload.get('reason'))
    if error == 'not_found':
        return u'unicum.gg does not know this vehicle.'
    return u'unicum.gg refused the rating (HTTP %s).' % code


def relink(reason):
    """What to do about a link the site will not accept, in one line.

    Its own function because the same answer arrives two ways: as the 401 a
    vote is refused with, and as a 200 saying `linked: false` on the read --
    which is an ANSWER and not a failure, and the one case where the panel
    must offer to make the link again rather than a retry.
    """
    return LINK_REFUSALS.get(reason, LINK_REFUSALS['bearer_unknown'])


def still_sending():
    """The line for a Send pressed while the last one is still on the wire."""
    return u'Your last opinion on this tank is still on its way to unicum.gg.'


def unanswered_read():
    """The line for a question the site did not answer.

    Nothing was being written, so nothing is at stake: the form says so and
    keeps its button, where the first version of it sat in "asking..." for as
    long as the player left it open.
    """
    return u'unicum.gg did not answer. Close this and open it again in a moment.'


def unanswered_write():
    """The line for a vote whose fate is genuinely unknown.

    It must not say "nothing was sent", which is what this said at first and
    is a claim nobody here can make: the request may have been recorded and
    the answer lost on the way back, and a player told it failed will send it
    again. So it says what is true and points at the one place that knows.
    """
    return (u'unicum.gg did not answer. Your opinion may or may not have been saved; '
            u'open the form again to see what it holds.')

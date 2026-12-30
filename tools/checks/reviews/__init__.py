# -*- coding: utf-8 -*-
"""Checks for the ratings collected in the game.

Six properties are worth protecting here, and none of them is visible from
the game without a tank, an account and a battle count the site agrees with.

**Nothing is sent under the wrong tank.** The editor is open on a vehicle while
the player can still click another one in the carousel, and a vote carries no
name -- only an id -- so a draft that followed the selection would quietly
publish one tank's stars under another tank's row.

**No answer is invented.** The site distinguishes six outcomes for a written
review and four refusals; the mod says which, in words a player can act on, or
it says nothing.

**The offer never nags.** It only speaks for a tank this client can see has
been played enough, that the site says has not been judged, that the player has
not waved away, and only while the box in the settings is ticked.

**The two offers are one.** The card after the battle and the card in the
garage ask the same question, so they share the gate and the refusal: "not now"
said on one screen is not asked again on the other, and their messages must
never be read by each other's half. The card after the battle asks about the
battle, though, and not about whatever the carousel has selected behind it.

**A failure is not an answer.** One unanswered read used to cost the feature
the rest of the session: the threshold stayed unknown, and nothing is offered
without it. It has to be asked for again, and a vote whose answer never came
must not be reported as a vote that was refused.

**Nothing crosses an account.** A read or a vote on the wire when the player
switches account must not be believed for the new one, which would hand it the
previous account's ratings or stop it being asked about a tank it has never
judged.
Split by subject so no one file runs long:
  - `asking`    -- whether to speak first about a tank at all, and which one.
  - `editor`    -- what the form may send, what it is told, what it refuses.
  - `openings`  -- one form per opening, one vote at a time.
  - `results`   -- the same offer on the battle results screen.
  - `recovery`  -- a failure is not an answer, and nothing crosses an account.
The fakes the checks share -- the session, the settings box, the account link
and the client's own item cache -- live in `_helpers`.
"""
from __future__ import absolute_import

from checks.reviews.asking import (check_review_battles, check_review_named,
                                   check_review_offer, check_review_tanks)
from checks.reviews.editor import (check_review_connect, check_review_editor,
                                   check_review_length,
                                   check_review_refusals, check_review_relink,
                                   check_review_vote, check_review_wording)
from checks.reviews.openings import check_review_openings, check_review_sending
from checks.reviews.recovery import check_review_identity, check_review_recovery
from checks.reviews.results import check_review_results

__all__ = [
    'check_review_offer',
    'check_review_battles',
    'check_review_tanks',
    'check_review_named',
    'check_review_vote',
    'check_review_wording',
    'check_review_connect',
    'check_review_editor',
    'check_review_length',
    'check_review_relink',
    'check_review_refusals',
    'check_review_openings',
    'check_review_sending',
    'check_review_results',
    'check_review_recovery',
    'check_review_identity',
]

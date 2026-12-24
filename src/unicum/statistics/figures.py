"""The pills a Gameface page draws: a rating, a battle count, a vehicle.

The Scaleform surfaces take their badges as `<IMG>` markup (see `badges.py`);
a page drawn in Gameface takes the same badge as three fields it puts in a
style. One drawing, two wrappings, rather than two drawings that drift -- the
Tab screen, the results screen and the room rows all ask here.

Every figure falls back to text and a colour when the badge cannot be drawn,
which happens for a whole session when the badge folder was not in the
client's resource index at startup.
"""
from __future__ import absolute_import

from unicum.core import badge_png
from unicum.statistics import badges as badge_lib

# What a figure with no band of its own is drawn on, when even the scale is
# missing: the page's own foreground, so it reads as text rather than as a
# pill of some colour nobody chose.
_PLAIN = '#F2F2F7'


def _column(widths, name):
    """The width of one column out of a caller's measurements, or 0.

    0 means "draw it to its own size", which is what a page that is not
    drawing columns wants: one pill after a name is not a column, and
    padding it there would be a gap in the middle of a sentence.
    """
    return int((widths or {}).get(name) or 0)


def columns(rows, metric):
    """{column: width} for a page drawing these rows as columns.

    A column is one width for every pill in it, and that width is not
    knowable from one row: 787 and 5 143 are eight pixels apart, and a list
    of pills each drawn to its own figure lines up nowhere. So the page is
    measured before it is drawn, and every pill of a column is drawn to the
    widest figure that column has to hold.

    The widest ON SCREEN, not the widest a figure can ever be. A count of
    four digits is twenty pixels wider than one of one, and padding every
    count to the largest a count can be would carry that on every row of a
    battle whose counts are all small.

    `rows` is (account rating or None, vehicle record or None) per player,
    and the figures here are measured the same way `vehicle_figures` and
    `rating_pill` draw them: a width measured one way and drawn another
    gives a column sized for something it does not hold.
    """
    widest = {}

    def widen(column, value):
        widest[column] = max(widest.get(column, 0), badge_png.width_of(value))

    for row in rows:
        value, record = row[0], row[1]
        # A row with no figure still stands in the rating's column, with the
        # word saying why, and a word can be wider than the numbers beside
        # it: measured here or the column is sized for what it does not hold.
        word = row[2] if len(row) > 2 else None
        if value is not None:
            widen('rating', int(round(value)))
        elif word:
            widen('rating', word)
        if record is None or not record.known or not record.battles:
            continue
        found = record.rating(metric) if metric else None
        if found is not None:
            widen('vehicle', int(round(found)))
        elif record.winrate is not None:
            widen('vehicle', badge_lib.winrate(record.winrate))
        widen('battles', badge_lib.count(record.battles))
    return widest


def headers(badges, widths, metric, window):
    """{column: chip} naming the columns of this screen, or {}.

    The chip a badge wears in the settings window and the one standing
    over a team's average in battle, drawn once more over each column
    here: a column headed TANK and a badge wearing TANK are one marking,
    and two drawings of it would drift into two conventions.

    All of them or none. A column left unnamed among named ones does not
    read as a column nobody named, it reads as a column that means
    something else -- and the two rating columns, the tank's and the
    player's, are exactly the pair a reader needs told apart.

    Each name is drawn to the width of the column it names, like every
    badge standing under it: a name the width of its own letters sits in
    the middle of a width it does not claim, and a header of three such
    names does not read as a header at all.

    Short names, because a chip stands over ONE column: WNX is 21 pixels
    wide and TANK 24, against columns of 24 and 32, while the two-word
    captions this mod writes elsewhere are 39 and 45 and would be wider
    than the column they name rather than drawn to it.
    """
    heads = {}
    for column, tag in (('rating', badge_lib.caption(metric, window, short=True)),
                        ('vehicle', badge_lib.ON_TANK),
                        ('battles', badge_lib.BATTLES)):
        if not widths.get(column):
            continue
        chip = chip_pill(badges, tag, widths[column])
        if chip is None:
            return {}
        heads[column] = chip
    return heads


def chip_pill(badges, tag, width=0):
    """{image, width, height} of the chip that names a column, or None.

    The same small dark label the mod stamps into the corner of a badge and
    stands over the team average in a battle: one drawing, so a column
    headed TANK and a badge wearing TANK are one marking rather than two
    conventions a reader has to learn.

    None when it cannot be drawn, which is the answer a header has to take
    all or nothing from: a column left unnamed among named ones reads as a
    column that means something else.
    """
    found = badges.chip_picture(tag, width) if tag else None
    if found is None:
        return None
    path, width, height = found
    return {'image': 'img://%s' % path, 'width': width, 'height': height}


def count_pill(badges, battles, width=0):
    """{image, width, height} of a battle-count pill, or {text, color}.

    The one neutral band, like every battle count this mod draws: the count
    has no scale of its own, and inventing a colour for it would claim a
    meaning that does not exist.

    `width` is the column this pill stands in, when it stands in one: drawn
    to their own sizes, 70 and 2 836 are a dozen pixels apart and no two
    rows line up. See `columns`.
    """
    text = badge_lib.count(battles)
    found = badges.picture(text, badge_lib.NEUTRAL, width)
    if found is not None:
        path, width, height = found
        return {'image': 'img://%s' % path, 'width': width, 'height': height}
    # `text`, not `value`: the count is already shortened and grouped (844,
    # 161k), and a page's own grouping would make "1 61k" of it.
    return {'text': text, 'color': badge_lib.NEUTRAL}


def rating_pill(badges, scales, metric, value, width=0):
    """{image, width, height} of a rating's badge, or {value, color}.

    The IMAGE, not a shape built in CSS. The mod draws this badge everywhere
    else -- above the vehicles, in the players panel, on the results screen
    -- from `badge_png`, on a fixed grid: 3px of padding, a 6px cell per
    digit, 2px between thousands, rounded corners, the band's colour, white
    text. Reproducing that in a stylesheet gets close and stays visibly not
    the same thing, which is what the first two attempts were. `img://`
    resolves in these pages: the language flags beside these badges are
    already drawn that way.
    """
    found = badges.image(metric, value, width) if metric else None
    if found is not None:
        path, width, height = found
        return {'image': 'img://%s' % path, 'width': width, 'height': height}
    color = scales.color(metric, value) if (metric and scales is not None) else None
    return {'value': int(round(value)), 'color': color or _PLAIN}


def absent_pill(badges, word, width=0):
    """{image, width, height} for the word standing in for a missing figure.

    The same drawing the Scaleform surfaces put in that column, wrapped the
    way this page wants it: `absent` is what both ask for, so the grey slot
    a player sees in the panel and the one they see here are one file.

    In text when it cannot be drawn, the way `rating_pill` hands over a
    figure whose badge it could not draw. There is one thing `Badges.absent`
    cannot answer -- the badge folder was not in the client's resource index
    when the client read it -- and it is not a passing one: it lasts the
    whole session, and it is the state every client patch starts in until
    the folder is there before the client looks. Returning None there put
    the row back where this word was written to rescue it from: a reader
    with no pill and no way to tell a mod that is working from one that is
    not. The words are three characters each, which both pages' digit
    grouping leaves alone.
    """
    found = badges.absent(word, width) if word else None
    if found is None:
        return absent_text(word)
    path, drawn, height = found
    return {'image': 'img://%s' % path, 'width': drawn, 'height': height}


def absent_text(word):
    """{value, color} for the word, on a page that styles the pill itself.

    `absent_pill`'s other half. The results screen builds every pill in CSS,
    its real ratings included, so a word drawn as an image there would be
    the one figure on the screen that is not made the way its neighbours
    are. The colour is the one the drawn badge is painted with, so the two
    surfaces say the same thing in the same grey.
    """
    from unicum.statistics.badges import ABSENT_COLOR
    return {'value': word, 'color': ABSENT_COLOR} if word else None


def vehicle_figures(badges, scales, record, metric, widths=None):
    """What a player does on one vehicle, as a page draws it, or None.

    None when there is nothing to say: a pair we hold no record for, or one
    with no battles in it. That is the answer the whole figure exists for, so
    it is never dressed up as a zero -- never played and played badly are
    different things.

    `scope` rides along because the two it can hold are not the same claim:
    'mode' is the mode being played, 'overall' is the vehicle over every mode
    at once, which is what the site sends back for a mode Wargaming publishes
    no per-vehicle block about. The page draws the second one quieter.
    """
    if record is None or not record.known or not record.battles:
        return None
    shown = {'scope': record.scope or 'overall',
             'battles': count_pill(badges, record.battles, _column(widths, 'battles'))}
    value = record.rating(metric) if metric else None
    if value is not None:
        shown['rating'] = rating_pill(badges, scales, metric, value,
                                      _column(widths, 'vehicle'))
    # No WN rating for this mode and there never will be: those scales are
    # built from expected values computed on random battles alone. The win
    # rate on the tank is the figure that survives.
    elif record.winrate is not None:
        shown['winrate'] = _winrate_pill(badges, scales, record.winrate,
                                         _column(widths, 'vehicle'))
    return shown


def _winrate_pill(badges, scales, value, width=0):
    text = badge_lib.winrate(value)
    color = scales.color('winrate', value, 'percent') if scales is not None else None
    found = badges.picture(text, color, width) if color else None
    if found is not None:
        path, width, height = found
        return {'image': 'img://%s' % path, 'width': width, 'height': height}
    return {'text': text, 'color': color or _PLAIN}

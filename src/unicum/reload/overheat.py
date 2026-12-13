"""The gun overheated, which on an auto-shoot gun is the only stop it makes.

An Ares fires 200 shells a minute out of a clip of 400 and heats six degrees a
shot: the gun locks at a hundred, and cooling back to zero, at half speed and
after a two-second delay, takes about 27 seconds (usa/components/guns.xml,
`temperatureGun` and `overheatGun` on every gun of that line; they are the
only guns in the game with the mechanic).

None of that reaches the reload the announcer follows. `onGunReloadTimeSet`
carries the gun's own reload, which here is the fifth of a second between two
shells, and the client drops even those while the trigger is held. The
overheat is a vehicle mechanic: OverheatGunComponent hands the ammo controller
an OverheatGunAmmoState, which goes out on `onAmmoStatesUpdated`.

What the client does have is the message. `sendReloadingCommand`, the call the
announcer already makes, asks the controller for a special reload message
before building a reload one, and the overheat mechanic answers with its own
chat command and the cooldown in seconds
(OverheatGunAmmoState.getSpecialReloadMessage). So nothing here says anything.
It only has to notice, and ask the same question the client would.
"""

# BATTLE_CHAT_COMMAND_NAMES.OVERHEATEDGUN, which is that string. Spelled out
# rather than imported: the constant is a plain name in chat_commands_consts,
# and this module is read outside the client as well.
OVERHEATED = 'OVERHEATEDGUN'

# Where messageArgs puts the cooldown in the command's arguments, which are a
# plain dict (chat_commands_consts.GENERIC_MESSENGER_ARGS.FLOAT_ARG_1).
SECONDS = 'floatArg1'


def cooldown(ammo):
    """Seconds the gun is locked for, or None when it is not overheated.

    None as well while the client cannot yet say how long: `getCoolingTime`
    answers -1 until the gun is actually cooling. Waiting for the number costs
    an update or two and keeps the announcement from carrying a figure the
    client itself does not have.
    """
    special = ammo.getSpecialReloadMessage()
    if not special:
        return None
    name, args = special
    if name != OVERHEATED:
        return None
    try:
        seconds = float(args[SECONDS])
    except (TypeError, ValueError, KeyError):
        return None
    return seconds if seconds > 0 else None


class Watch(object):
    """Answers the moment the gun overheats, and only that moment.

    The state is reported again on every mechanic update, the temperature's
    own among them, so without this one overheat would be announced as often
    as the gun cooled a degree.
    """

    def __init__(self):
        self._overheated = False

    def look(self, ammo):
        """The cooldown if the gun has just overheated, else None."""
        seconds = cooldown(ammo)
        was, self._overheated = self._overheated, seconds is not None
        if was:
            return None
        return seconds

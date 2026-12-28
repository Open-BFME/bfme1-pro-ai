# The native brain

Scripts order whole teams every few seconds and know only counts. What a player does with his army (which battalion goes
where, formation, targets, abilities, pulling back) is C++ that runs inside the game's logic, for every Hard AI player,
once a second. It sees what that player sees (fog of war, stealth) and has a budget of 150 orders a minute, with up to 25 saved for a burst.

## Play with it

You need Python 3, nothing else, and the exe of Patch 2.22:

    python3 native/patch.py /path/to/BFME1/lotrbfme.exe      # writes lotrbfme-proai.exe beside it
    lotrbfme-proai.exe -mod C:\path\to\pro.All.big

Your own exe is never changed, and any other exe is refused. Everybody in a network game needs the same patched exe and
the same mod. The patched exe also lets you place beacons with Ctrl+B in Solo Play > Skirmish.

## Write a behaviour

`brain.h` is the whole API, with comments. A behaviour is one function in `behaviours/NAME.cpp` and one line in
`behaviours/list.h` (name, function, priority, on or off). This simplified version of `drummers` keeps two
Drummer Trolls with the other trolls:

```cpp
// Two Drummer Trolls walk with the biggest group of trolls and roar when it meets the enemy.
static void drummers() {
    enum { REACH = 300, BESIDE = 80 };
    Unit *centre = 0;
    int most = 2;                                           // fewer trolls are not worth a drum
    for (Unit *t = 0; (t = next(t, OWN, TROLL)) != 0;) {
        if (named(t, "Drummer")) continue;
        int around = men_near(t->x, t->y, REACH, OWN, TROLL);
        if (around > most) { most = around; centre = t; }
    }
    int count = 0;
    for (Unit *d = 0; (d = next(d, OWN, TROLL)) != 0;) {
        if (!named(d, "Drummer")) continue;
        if (centre == 0 || ++count > 2) { release(d); continue; }
        if (!claim(d, 3)) continue;                         // something more important has it
        Note *n = note(d);
        if (n->v[0] != centre->id) { n->v[0] = centre->id; say("joins", d, centre->id, most); }
        if (nearest(d->x, d->y, 350, ENEMY, ARMY)) use(d, "Command_SpecialAbilityRoar");   // nothing happens until it is ready
        if (distance(d, centre) > BESIDE) move(d, centre->x, centre->y);
    }
}
```

What to know:

- Say every second what you want. The same order again is free and does not interrupt the unit; a new one costs one of
  the player's orders.
- A script's order replaces yours at any time unless you `claim()` the unit. Claim, and claim again every second, for as
  long as you need it. When the claim ends the unit gets the last order the scripts had for it.
- `move()` makes the unit passive, so that it keeps walking under fire; every other order and the end of the walk undo it.
- Pointers to units are valid during the call only. Keep ids, in `note(u)` or `player_note()`, never in a static variable.
- Scripts and brain talk through `counter()` and `flag()`: the player's own script counters, both ways.
- Everything must come out the same on every machine. The API is safe; the clock, the local player, the mouse, the screen
  and uninitialised variables are not.
- An unknown button, upgrade or behaviour name, or a full table, stops the game with the reason in the log.

## Crashes of the original game, repaired

`fixes.cpp` repairs four faults of the game itself, for everybody who plays with the patched exe, with or without a brain. Each does something
only where the game used to crash; a match without such a moment is the same, move for move.

| Crash at | What happened | Now |
|---|---|---|
| `0x00678833` | A flying beast or the eagle lifts a man who is just walking out of a hall, the grab destroys the hall, and the hall's last act enrols him in his battalion. When he dies the battalion keeps him on its list | The battalion lets him go, as when a beast grabs him out of a finished battalion |
| `0x00678833` | A battalion is merged with one that was merged or changed formation in the same frame, and takes over a banner carrier who is already deleted | Such a battalion cannot be merged, and nobody takes in a deleted man |
| `0x00679407` | A busy unit gets the order to guard something, which is gone when the unit is free | The order lapses |
| `0x004EE7D6`, `0x004F0E11` | A garrisoned building remembers a script team that has been deleted meanwhile, and goes back to it | It goes back to its owner's standing team |

## Known limits

- `enter()` works for siege towers and buildings that take a garrison; castle parts are refused, because soldiers sent into
  them vanish. `use_at()` is the one order that no test game has exercised yet.
- `reachable()` answers for free ground; the spot a building stands on counts as blocked.
- `base_of()` is the citadel. Buildings you saw earlier but do not see now are not listed: only what is visible counts.
- The spears (`PIKE`) are recognised by name, as the ini files have no kind for them; add new units in `kind_of()`.
- At most 32 behaviours, 3000 units and 12,000 soldiers.

## Build and test

    python3 native/build.py OPEN_BFME_1 lotrbfme.exe                    # payload.bin, what patch.py installs
    python3 native/build.py OPEN_BFME_1 lotrbfme.exe --test RUNNER OUT  # the same in the headless test runner (bench/)

Environment variables, read at the start of a match (in a network game they must be the same for everybody):

| | |
|---|---|
| `BFME_BRAIN=0` | no brain: the game is move for move the one without it |
| `BFME_BRAIN=a,b` | only these behaviours, also ones that are off in the list |
| `BFME_BRAINPLAYERS=13` | only for Player_1 and Player_3, to play a side with it against a side without |
| `BFME_LOG=FILE` | one line per order, claim and `say()`, and every 50 seconds the cost and the orders per player |

`BFME_BRAIN=watch` writes every unit each player sees to the log. `BFME_BRAIN=drill` gives every sort of order in turn and
logs whether it was carried out: run it after every change to `brain.cpp`.

The test runner also checks the lists of men and the teams after every frame when `BFME_LISTS=1` is set (`check.cpp`); `python3 bench/lists.py
TRACE` reads the result and fails if somebody was ever listed dead, deleted or twice. `BFME_STRESS=1` (`stress.cpp`) sends beasts and trolls at men
who are walking out of halls that are about to fall, again and again. Without the repairs such a game crashes within minutes.
`BFME_STRESS=combine` orders two battalions at a time to combine with the same third one, beside a human who does nothing.

## How it works

`patch.py` appends one section with our code to the exe and changes: the entry of `ScriptEngine::update` (the brain runs
there, once per logic frame, before the scripts), the entry of `AIUpdateInterface::aiDoCommand` (a script's order to a
claimed unit is dropped), the beginning and the end of `ScriptEngine::executeActions` (so that only a script's order is dropped: the game's own
rules give orders under the same mark, a dying troll's last rage for one), three instructions behind the beacon key, and the five places of `fixes.cpp`. Orders are given to the battalion's object, as a
player's click does; orders to single soldiers do not hold. State lives in the section, starts at zero with every match,
and is not in saved games: after loading, the brain starts afresh.

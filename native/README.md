# The native brain

Scripts order whole teams every few seconds and know only counts. What a player does with his army (which battalion goes
where, formation, targets, abilities, pulling back) is C++ that runs inside the game's logic, for every Hard AI player,
once a second. It sees what that player sees (fog of war, stealth) and has a budget of 150 orders a minute, with up to 25 saved for a burst.

## Play with it

You need Python 3 and the game with Patch 2.22:

    python3 extract.py /path/to/BFME1                        # its ini files, from which patch.py takes what units cost and do
    python3 native/patch.py /path/to/BFME1/lotrbfme.exe      # writes lotrbfme-proai.exe beside it
    lotrbfme-proai.exe -mod C:\path\to\pro.All.big

Your own exe is never changed, and any other exe is refused. Everybody in a network game needs the same patched exe and
the same mod. The patched exe also lets you place beacons with Ctrl+B in Solo Play > Skirmish.

## The general

A Hard AI of a faction that has a file in `factions/` is owned by the general (`general/`) from the first second. His scripts rest: two hooks
let `ScriptEngine`'s script runner and `AIPlayer::update` return at once for him, so the mod stays as it is and nobody else can be affected.
The general starts only when `features/fair.py` has taken EA's bonuses away (flag `nx_Fair`).

**Whom he leaves to the scripts** is decided once, at the start of the match, in `left_to_the_scripts()` (`general.cpp`), and logged as `stays_out` with
the reason: Isengard (`plays` is 0), and every player who has a human ally, because the general does not answer Ctrl+B yet. Observers do not count.

| File | Decides |
|---|---|
| `general/memory.cpp` | what is known of the enemy: men with place and time of the last look, houses until bare ground is seen |
| `general/economy.cpp` | what to buy, where to build, what to tear down. A strategy is a list of steps; the first that is not fulfilled is bought or saved for |
| `general/mix.cpp` | the next battalion: the strategy's shares, bent by at most half towards what does well against the enemies seen, never below the faction's floors |
| `general/goals.cpp` | where each squad goes: land, raids, the watch, pushes; where the next army waits; who leaves a fight; the gate |
| `general/squads.cpp` | how a squad walks, forms up, fights, tears down and falls back; whether his castle is open |
| `general/powers.cpp` | what to learn and where to cast, one rule for each kind of effect; nothing is called within 650 of a base |

The behaviours below stay as specialists: they have a higher priority and take a battalion from its squad while they have something better for
it. `stone_throwers` (Treebeard and the Ents, as engines) works for the general only. `army`, `plots` and `claimers` serve the scripts and are skipped for a player whom the general owns.

**Squads.** Two armies, three raiders (one battalion of riders each, the first foot in pairs), three parties that take land, and the *watch*.

- A **push** stays with its target until that is done or proves impossible (`achieved()`). It never asks on the way where it would be best now.
- **A few enemies at home** are the watch's business: the nearest battalions worth 1.2 times as much. The armies come home only from 40% of our
  army's worth upward (`call_out()`). An outer farm gets help only from whoever is at hand.
- **The next army waits** at our most forward quiet farm, or at home while the enemy is much stronger (`choose_gathering()`).
- **Each dear battalion leaves a losing fight on its own** (`leaves_fight()`), except in front of our own keep.
- **A castle counts as open** only when there has been a way for ten seconds: his gate also opens for his own men (`watch_gates()`). A shut one
  needs engines; the army fetches them, and they do not leave home without it.
- **The command limit** is a budget: above 70% only the dearer battalions are trained, and room for two engines is kept in front of a castle.

The thresholds stand together at the top of `general.h` and are meant to be tuned.

**A new faction** is one file in `factions/` and a line in `general.cpp`: battalions with their roles, farms, powers by kind of effect, floors,
and at least two strategies. A strategy may have floors of its own, and `draws` says how often a match opens with it, by the side of the enemy (`""`: never).
A breed without a share (free orcs, drummers, engines) comes only from the plan's `TRAIN` steps, which then stay in
force; `RETIRE` names a hall whose time is over; the role `R_APART` is for units a specialist leads, `R_BREACH` for those whose blows open a gate. `bench/test_general.cpp` checks that it is complete. The core names no faction, unit or map (`bench/test_general.py`).

**Log:** with `BFME_LOG` every big decision is one line, `{"ev":"why","do":"pushes","because":"the best place: gold needed, ours","n":[x,y,...]}`.

**The matchup table** (`general/sorts.h`) is empty in the repository. `matchups.py` works it out from the player's own ini files and `patch.py`
puts it into the exe it writes; with other game files the exe, and with it the match code, differs.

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

`fixes.cpp` repairs four faults of the game itself, for everybody who plays with the patched exe, with or without a brain. The exe of 28 Dec 2026 has the 2.22 team's own repairs of the same four; there ours stay out (`EXES` in `build.py`). Each does something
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

    python3 native/build.py OPEN_BFME_1 OLD.exe NEW.exe                 # both exes of EXES in build.py -> payload.bin, what patch.py installs
    python3 native/build.py OPEN_BFME_1 lotrbfme.exe --test RUNNER OUT  # the same in the headless test runner (bench/)

Environment variables, read at the start of a match (in a network game they must be the same for everybody):

| | |
|---|---|
| `BFME_BRAIN=0` | no brain: the game is move for move the one without it |
| `BFME_BRAIN=a,b` | only these behaviours, also ones that are off in the list |
| `BFME_BRAINPLAYERS=13` | only for Player_1 and Player_3, to play a side with it against a side without |
| `BFME_GENERALS=13` | only Player_1 and Player_3 may get a general; the others play as if there were none |
| `BFME_PLAN=NAME` | the general starts with this strategy |
| `BFME_LOG=FILE` | one line per order, claim and `say()`, and every 50 seconds the cost and the orders per player |

`BFME_BRAIN=watch` writes every unit each player sees to the log. `BFME_BRAIN=drill` gives every sort of order in turn and
logs whether it was carried out: run it after every change to `brain.cpp`.

The test runner also checks the lists of men and the teams after every frame when `BFME_LISTS=1` is set (`check.cpp`); `python3 bench/lists.py
TRACE` reads the result and fails if somebody was ever listed dead, deleted or twice. `BFME_STRESS=1` (`stress.cpp`) sends beasts and trolls at men
who are walking out of halls that are about to fall, again and again. Without the repairs such a game crashes within minutes.
`BFME_STRESS=combine` orders two battalions at a time to combine with the same third one, beside a human who does nothing.

## How it works

`patch.py` appends one section with our code to the exe and changes: the entry of `ScriptEngine::update` (the brain runs
there, once per logic frame, before the scripts), the entries of the function that runs one script and of `AIPlayer::update` (both return
at once for a player whom the general owns), the entry of `AIUpdateInterface::aiDoCommand` (a script's order to a
claimed unit is dropped), the beginning and the end of `ScriptEngine::executeActions` (so that only a script's order is dropped: the game's own
rules give orders under the same mark, a dying troll's last rage for one), three instructions behind the beacon key, and the five places of `fixes.cpp`. Orders are given to the battalion's object, as a
player's click does; orders to single soldiers do not hold. State lives in the section, starts at zero with every match,
and is not in saved games: after loading, the brain starts afresh. The general finds in script counters, which are saved, that he owns a
player, with which strategy and which houses have done their work; everything else he reads from the map.

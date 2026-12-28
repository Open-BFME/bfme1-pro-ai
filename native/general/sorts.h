// The sorts of battalions whose worth against each other is known. The numbers are the game's own: matchups.py works them out from the
// player's ini files and patch.py writes them here, so they are not in this repository.
enum { SORTS_KNOWN = 26, JOINED_KNOWN = 10 };
static const char *const SORT_NAMES[SORTS_KNOWN] = {
    "GondorFighterHorde",
    "GondorTowerShieldGuardHorde",
    "GondorArcherHorde",
    "GondorRangerHorde",
    "GondorKnightHorde",
    "GondorTrebuchet",
    "RohanPeasantHorde",
    "RohanArcherHorde",
    "RohanElvenWarriorHorde",
    "RohanRohirrimHorde",
    "RohanRohirrimArcherHorde",
    "IsengardFighterHorde",
    "IsengardPikemanHorde",
    "IsengardUrukCrossbowHorde",
    "IsengardBeserker",
    "IsengardWargRiderHorde",
    "IsengardBallista",
    "IsengardBatteringRam",
    "MordorFighterHorde",
    "MordorArcherHorde",
    "MordorEasterlingHorde",
    "MordorHaradrimHorde",
    "MordorMountainTroll",
    "MordorDrummerTroll",
    "MordorMumakil",
    "MordorCatapult",
};
// Parts of the names of all houses that earn, whoever owns them.
static const char *const EARNS[] = {"Farm", "LumberMill", "SlaughterHouse", "Furnace", "Forge", 0};
// What two battalions become when they join.
static const struct { const char *name; signed char a, b; } JOINED[JOINED_KNOWN] = {
    {"GondorFighterArcherComboHorde", 0, 2},
    {"GondorFighterGondorTowerShieldGuardComboHorde", 0, 1},
    {"GondorFighterRangerComboHorde", 0, 3},
    {"GondorTowerArcherComboHorde", 1, 2},
    {"GondorTowerRangerComboHorde", 1, 3},
    {"IsengardCrossbowPikemanComboHorde", 12, 13},
    {"IsengardFighterCrossbowComboHorde", 11, 13},
    {"IsengardFighterPikemanComboHorde", 11, 12},
    {"MordorFighterArcherComboHorde", 18, 19},
    {"RohanPeasantArcherComboHorde", 6, 7},
};
// match[a][b]: 16 x log2 of how much better the same gold does in a than in b when the two meet
struct MatchTable { char magic[8]; short cost[SORTS_KNOWN], men[SORTS_KNOWN]; signed char match[SORTS_KNOWN][SORTS_KNOWN]; };
extern "C" __declspec(dllexport) MatchTable match_table = {"NOTABLE", {1}, {1}, {{1}}};

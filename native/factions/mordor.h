// Mordor. From the same games: two Orc Pits first, free orcs from both without a pause, two flags at 0:24, Slaughterhouses (they make trolls cheaper);
// Easterlings against riders, trolls from 6:00 to 8:00 on in threes to fives, a Drummer Troll behind them, Gothmog at 8:00, the Witch-king at 14:00,
// catapults from 15:00. Hardly any archers and no research before 15:00. Orcs cost nothing but command points, so the plan holds a number of them
// ready and the mix counts only what is paid for. The Witch-king comes before any Nazgul.
static const Breed MORDOR_BREEDS[] = {
    {"MordorFighterHorde", R_LINE, "MordorArcherHorde"},
    {"MordorArcherHorde", R_SHOOT, 0},
    {"MordorEasterlingHorde", R_SPEAR, 0},
    {"MordorHaradrimHorde", R_SHOOT, 0},
    {"MordorMountainTroll", R_LINE | R_BREACH, 0},
    {"MordorDrummerTroll", R_APART, 0},
    {"MordorMumakil", R_APART, 0},
    {"MordorCatapult", R_ENGINE, 0},
};
static const int MORDOR_FLOORS[] = {30, 10, 0};
static const char *const MORDOR_FARMS[] = {"SlaughterHouse", 0};
static const char *const MORDOR_PLOTS[] = {"OuterSlaughterHouse", "LumberMill", 0}, *const MORDOR_PLOT_HOUSES[] = {"OuterSlaughterHouse", "LumberMill", 0};
static const Power MORDOR_POWERS[] = {
    {"SCIENCE_EyeofSauron", "SpellBookEyeofSauron", HELP_MEN, 150, 500},
    {"SCIENCE_Taint", "SpellBookTaint", GROVE, 190, 600},
    {"SCIENCE_Industry", "SpellBookIndustry", HELP_HOUSES, 50, 0},
    {"SCIENCE_Scavenger", "SpellBookScavenger", LASTING, 0, 0},
    {"SCIENCE_Darkness", "SpellBookDarkness", WHOLE_ARMY, 0, 2000},
    {"SCIENCE_BalrogAlly", "SpellBookBalrogAlly", CALL, 75, 1500},
};
// Orcs hold the map until there are trolls enough for a fist; the drummer behind them, then the Witch-king over them.
static const Step MORDOR_TROLLS[] = {
    {BUILD, "MordorOrcPit", 1, 0}, {TRAIN, "MordorFighterHorde", 5, 0}, {BUILD, "MordorOrcPit", 2, 0},
    {BUILD, "SlaughterHouse", 2, 200},
    {TRAIN, "MordorFighterHorde", 10, 600}, {FORTIFY, "EvilSentryTower", 2, 900},
    {BUILD, "SlaughterHouse", 3, 900},
    {BUILD, "MordorTrollCage", 1, 1300}, {TRAIN, "MordorArcherHorde", 2, 1500},
    {BUILD, "SlaughterHouse", 4, 1500},
    {MUSTER, "", 15, 1500}, {FORTIFY, "EvilSentryTower", 4, 1800},
    {TRAIN, "MordorDrummerTroll", 1, 2100},
    {HIRE, "MordorGothmogMultiplayer", 1, 2400},
    {RETIRE, "MordorOrcPit", 1, 2400}, {BUILD, "MordorHaradrimPalace", 1, 2400},
    {MUSTER, "", 18, 2400},
    {TRAIN, "MordorDrummerTroll", 2, 3000},
    {HIRE, "MordorWitchKingOnFellBeast", 1, 3300},
    {MUSTER, "", 22, 3300},
    {BUILD, "MordorSiegeWorks", 1, 4500}, {TRAIN, "MordorCatapult", 2, 4500},
    {HIRE, "MordorFellBeast", 1, 4800},
    {RESEARCH, "Upgrade_TechnologyMordorBasicTraining", 1, 4800}, {EQUIP, "Upgrade_MordorBasicTraining", 20, 4800}, {EQUIP, "Upgrade_MountainTrollVeterancy", 8, 5100},
    {MUSTER, "", 48, 1500},
};
// Against riders: Easterlings in front, Haradrim behind them, both walk beside the catapults that break walls and towers. Fewer trolls, and later.
static const Step MORDOR_PIKES[] = {
    {BUILD, "MordorOrcPit", 1, 0}, {TRAIN, "MordorFighterHorde", 5, 0}, {BUILD, "MordorOrcPit", 2, 0},
    {BUILD, "SlaughterHouse", 2, 200},
    {BUILD, "MordorHaradrimPalace", 1, 700}, {TRAIN, "MordorHaradrimHorde", 3, 700},
    {TRAIN, "MordorFighterHorde", 10, 700}, {FORTIFY, "EvilSentryTower", 2, 900}, {BUILD, "SlaughterHouse", 3, 900},
    {TRAIN, "MordorEasterlingHorde", 3, 1000}, {TRAIN, "MordorArcherHorde", 2, 1200},
    {BUILD, "MordorTrollCage", 1, 1500}, {BUILD, "SlaughterHouse", 4, 1600},
    {MUSTER, "", 17, 1600}, {FORTIFY, "EvilSentryTower", 4, 1800},
    {TRAIN, "MordorDrummerTroll", 1, 2200}, {HIRE, "MordorGothmogMultiplayer", 1, 2400},
    {RETIRE, "MordorOrcPit", 1, 2600},
    {BUILD, "MordorSiegeWorks", 1, 2800}, {TRAIN, "MordorCatapult", 2, 2800},
    {MUSTER, "", 20, 2800},
    {HIRE, "MordorWitchKingOnFellBeast", 1, 3600},
    {TRAIN, "MordorDrummerTroll", 2, 3600}, {TRAIN, "MordorCatapult", 4, 3600},
    {RESEARCH, "Upgrade_TechnologyMordorBasicTraining", 1, 4500}, {EQUIP, "Upgrade_MordorBasicTraining", 20, 4500}, {EQUIP, "Upgrade_MountainTrollVeterancy", 8, 5100},
    {HIRE, "MordorFellBeast", 1, 5100},
    {MUSTER, "", 48, 1500},
};
// Trolls first, then Mumakil in pairs through the crowds while the trolls hold; Haradrim behind them.
static const Step MORDOR_MUMAKS[] = {
    {BUILD, "MordorOrcPit", 1, 0}, {TRAIN, "MordorFighterHorde", 5, 0}, {BUILD, "MordorOrcPit", 2, 0},
    {BUILD, "SlaughterHouse", 2, 200},
    {TRAIN, "MordorFighterHorde", 9, 600}, {FORTIFY, "EvilSentryTower", 2, 900},
    {BUILD, "SlaughterHouse", 3, 900}, {TRAIN, "MordorArcherHorde", 2, 1000},
    {BUILD, "MordorTrollCage", 1, 1300}, {BUILD, "SlaughterHouse", 4, 1500},
    {MUSTER, "", 13, 1500}, {FORTIFY, "EvilSentryTower", 4, 1800},
    {RETIRE, "MordorOrcPit", 1, 2200},
    {BUILD, "MordorMumakilPen", 1, 2200}, {TRAIN, "MordorMumakil", 2, 2200},
    {TRAIN, "MordorDrummerTroll", 1, 2700}, {HIRE, "MordorGothmogMultiplayer", 1, 2700},
    {MUSTER, "", 15, 2700},
    {TRAIN, "MordorMumakil", 3, 3000}, {BUILD, "MordorHaradrimPalace", 1, 3000},
    {HIRE, "MordorWitchKingOnFellBeast", 1, 3600},
    {TRAIN, "MordorMumakil", 4, 4200},
    {HIRE, "MordorFellBeast", 1, 4500},
    {RESEARCH, "Upgrade_TechnologyMordorBasicTraining", 1, 4800}, {EQUIP, "Upgrade_MordorBasicTraining", 20, 4800}, {EQUIP, "Upgrade_MountainTrollVeterancy", 8, 5100},
    {MUSTER, "", 48, 1500},
};
static const Strategy MORDOR_STRATEGIES[] = {
    //                        Orcs Archers Easterlings Haradrim Trolls (drummers, mumakil and catapults come from the plan)
    {"orcs_and_trolls", {0, 10, 15, 10, 65}, 45, MORDOR_TROLLS, sizeof(MORDOR_TROLLS) / sizeof(Step), 0, "Gondor 4,Rohan 4,Isengard 1,Mordor 1"},
    {"easterlings_and_catapults", {0, 10, 35, 15, 40}, 45, MORDOR_PIKES, sizeof(MORDOR_PIKES) / sizeof(Step), 0, ""},
    {"mumakil", {0, 10, 15, 20, 55}, 45, MORDOR_MUMAKS, sizeof(MORDOR_MUMAKS) / sizeof(Step), 0, "Gondor 1,Rohan 1"},
};

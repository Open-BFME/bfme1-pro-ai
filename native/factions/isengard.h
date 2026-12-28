// Isengard. From the same games: Uruk Pit in the first seconds, two flags, Furnaces; Pikes and Berserkers from 3:00, Lurtz at 8:30,
// Armoury and research from 8:30, Crossbows from 10:00, Saruman at 15:00, Ballistas from 17:00.
static const Breed ISENGARD_BREEDS[] = {
    {"IsengardFighterHorde", R_LINE, "IsengardUrukCrossbowHorde"},
    {"IsengardPikemanHorde", R_SPEAR, "IsengardUrukCrossbowHorde"},
    {"IsengardUrukCrossbowHorde", R_SHOOT, 0},
    {"IsengardBeserker", R_LINE | R_LONE, 0},                // the ini's spelling
    {"IsengardWargRiderHorde", R_RIDE, 0},
    {"IsengardBallista", R_ENGINE, 0},
};
static const int ISENGARD_FLOORS[] = {30, 15, 10};
static const char *const ISENGARD_FARMS[] = {"Furnace", 0};
static const char *const ISENGARD_PLOTS[] = {"OuterSlaughterHouse", "LumberMill", 0}, *const ISENGARD_PLOT_HOUSES[] = {"OuterSlaughterHouse", "LumberMill", 0};
static const Power ISENGARD_POWERS[] = {
    {"SCIENCE_WarChant", "SpellBookWarChant", HELP_MEN, 105, 500},
    {"SCIENCE_Industry", "SpellBookIndustry", HELP_HOUSES, 50, 0},
    {"SCIENCE_PalantirVision", "SpellBookPalantirVision", SPY, 130, 0},
    {"SCIENCE_FueltheFires", "SpellBookFueltheFires", LASTING, 0, 0},
    {"SCIENCE_Taint_Isengard", "SpellBookTaintIsengard", GROVE, 190, 600},
    {"SCIENCE_BalrogAlly", "SpellBookBalrogAlly", CALL, 75, 1500},
};
// Pikes and Crossbows, joined, behind a screen of Uruks; Berserkers raid.
static const Step ISENGARD_PIKES[] = {
    {BUILD, "IsengardUrukPit", 1, 0}, {TRAIN, "IsengardFighterHorde", 1, 0}, {BUILD, "Furnace", 1, 0},
    {TRAIN, "IsengardFighterHorde", 4, 0},
    {BUILD, "Furnace", 3, 0},
    {TRAIN, "IsengardPikemanHorde", 2, 900}, {TRAIN, "IsengardBeserker", 1, 900},
    {FORTIFY, "EvilSentryTower", 2, 1100},
    {BUILD, "Furnace", 4, 900}, {TRAIN, "IsengardUrukCrossbowHorde", 2, 1200},
    {BUILD, "Furnace", 5, 1400}, {BUILD, "Furnace", 6, 1900},
    {MUSTER, "", 11, 1300},
    {BUILD, "IsengardArmory", 1, 2000},
    {HIRE, "IsengardLurtz", 1, 2300}, {FORTIFY, "EvilSentryTower", 5, 2400},
    {RESEARCH, "Upgrade_TechnologyIsengardBasicTraining", 1, 2400}, {EQUIP, "Upgrade_IsengardBasicTraining", 4, 0}, {BUILD, "Furnace", 7, 2400},
    {RESEARCH, "Upgrade_TechnologyIsengardHeavyArmor", 1, 2700}, {EQUIP, "Upgrade_IsengardHeavyArmor", 4, 0},
    {BUILD, "IsengardSiegeWorks", 1, 3000}, {TRAIN, "IsengardBallista", 2, 0},
    {MUSTER, "", 16, 0},
    {RESEARCH, "Upgrade_TechnologyIsengardFireArrows", 1, 3000}, {EQUIP, "Upgrade_IsengardFireArrows", 4, 0},
    {BUILD, "IsengardWargPit", 1, 3600}, {TRAIN, "IsengardWargRiderHorde", 2, 0},
    {RESEARCH, "Upgrade_TechnologyIsengardForgedBlades", 1, 3000}, {EQUIP, "Upgrade_IsengardForgedBlades", 4, 0},
    {MUSTER, "", 20, 0},
    {HIRE, "IsengardSaruman", 1, 4200},
    {TRAIN, "IsengardBallista", 4, 0},
    {EQUIP, "Upgrade_IsengardBasicTraining", 24, 0}, {EQUIP, "Upgrade_IsengardHeavyArmor", 24, 0}, {EQUIP, "Upgrade_IsengardFireArrows", 24, 0}, {EQUIP, "Upgrade_IsengardForgedBlades", 24, 0},
    {MUSTER, "", 48, 0},
};
// Wargs hold the map and hunt archers and farms, Uruks with Crossbows carry the push.
static const Step ISENGARD_WARGS[] = {
    {BUILD, "IsengardUrukPit", 1, 0}, {TRAIN, "IsengardFighterHorde", 1, 0}, {BUILD, "Furnace", 1, 0},
    {TRAIN, "IsengardFighterHorde", 3, 0},
    {BUILD, "Furnace", 3, 0},
    {BUILD, "IsengardWargPit", 1, 1000}, {TRAIN, "IsengardWargRiderHorde", 2, 0},
    {TRAIN, "IsengardFighterHorde", 5, 0}, {FORTIFY, "EvilSentryTower", 2, 1200}, {TRAIN, "IsengardUrukCrossbowHorde", 2, 1500},
    {BUILD, "Furnace", 4, 1300}, {BUILD, "Furnace", 6, 1800},
    {MUSTER, "", 11, 1600},
    {HIRE, "IsengardSharku", 1, 2300}, {FORTIFY, "EvilSentryTower", 5, 2400}, {BUILD, "IsengardArmory", 1, 2200},
    {RESEARCH, "Upgrade_TechnologyIsengardBasicTraining", 1, 2300}, {EQUIP, "Upgrade_IsengardBasicTraining", 4, 0},
    {RESEARCH, "Upgrade_TechnologyIsengardHeavyArmor", 1, 2600}, {EQUIP, "Upgrade_IsengardHeavyArmor", 4, 0},
    {BUILD, "IsengardSiegeWorks", 1, 3000}, {TRAIN, "IsengardBallista", 2, 0},
    {MUSTER, "", 15, 0},
    {RESEARCH, "Upgrade_TechnologyIsengardForgedBlades", 1, 2900}, {EQUIP, "Upgrade_IsengardForgedBlades", 4, 0},
    {HIRE, "IsengardLurtz", 1, 3000},
    {RESEARCH, "Upgrade_TechnologyIsengardFireArrows", 1, 3300}, {EQUIP, "Upgrade_IsengardFireArrows", 4, 0},
    {BUILD, "IsengardUrukPit", 2, 3300},
    {MUSTER, "", 20, 0},
    {HIRE, "IsengardSaruman", 1, 4500},
    {TRAIN, "IsengardBallista", 4, 0},
    {EQUIP, "Upgrade_IsengardBasicTraining", 24, 0}, {EQUIP, "Upgrade_IsengardHeavyArmor", 24, 0}, {EQUIP, "Upgrade_IsengardForgedBlades", 24, 0}, {EQUIP, "Upgrade_IsengardFireArrows", 24, 0},
    {MUSTER, "", 48, 0},
};
// Berserkers in pairs burn farms and halls, Pikes, Uruks and towers hold the base, and the gold goes into Furnaces, Lurtz and Saruman; joined
// battalions with all upgrades come late.
static const Step ISENGARD_RAIDERS[] = {
    {BUILD, "IsengardUrukPit", 1, 0}, {TRAIN, "IsengardFighterHorde", 1, 0}, {BUILD, "Furnace", 1, 0},
    {TRAIN, "IsengardFighterHorde", 3, 0},
    {BUILD, "Furnace", 3, 0},
    {TRAIN, "IsengardBeserker", 2, 800}, {FORTIFY, "EvilSentryTower", 2, 900}, {BUILD, "Furnace", 4, 900},
    {TRAIN, "IsengardPikemanHorde", 2, 1100}, {TRAIN, "IsengardBeserker", 4, 1300},
    {BUILD, "Furnace", 5, 1400}, {FORTIFY, "EvilSentryTower", 4, 1500},
    {MUSTER, "", 8, 1300}, {BUILD, "Furnace", 7, 1900},
    {BUILD, "IsengardArmory", 1, 2100}, {FORTIFY, "EvilSentryTower", 6, 2100},
    {RESEARCH, "Upgrade_TechnologyIsengardBasicTraining", 1, 2200}, {EQUIP, "Upgrade_IsengardBasicTraining", 3, 0},
    {HIRE, "IsengardLurtz", 1, 2300},
    {RESEARCH, "Upgrade_TechnologyIsengardHeavyArmor", 1, 2600}, {EQUIP, "Upgrade_IsengardHeavyArmor", 3, 0},
    {MUSTER, "", 11, 2400},
    {HIRE, "IsengardSaruman", 1, 3000},
    {RESEARCH, "Upgrade_TechnologyIsengardForgedBlades", 1, 3300}, {EQUIP, "Upgrade_IsengardForgedBlades", 3, 0},
    {RESEARCH, "Upgrade_TechnologyIsengardFireArrows", 1, 3600}, {EQUIP, "Upgrade_IsengardFireArrows", 4, 0},
    {MUSTER, "", 15, 0},
    {BUILD, "IsengardSiegeWorks", 1, 3900}, {TRAIN, "IsengardBallista", 2, 0},
    {BUILD, "IsengardWargPit", 1, 4200},
    {MUSTER, "", 20, 0},
    {TRAIN, "IsengardBallista", 4, 0},
    {EQUIP, "Upgrade_IsengardBasicTraining", 24, 0}, {EQUIP, "Upgrade_IsengardHeavyArmor", 24, 0}, {EQUIP, "Upgrade_IsengardForgedBlades", 24, 0}, {EQUIP, "Upgrade_IsengardFireArrows", 24, 0},
    {MUSTER, "", 48, 0},
};
static const Strategy ISENGARD_STRATEGIES[] = {
    //                     Uruks Pikes Crossbows Berserkers Wargs
    {"pikes_and_crossbows", {20, 30, 35, 5, 10}, 35, ISENGARD_PIKES, sizeof(ISENGARD_PIKES) / sizeof(Step)},
    {"wargs_and_uruks", {30, 10, 30, 0, 30}, 35, ISENGARD_WARGS, sizeof(ISENGARD_WARGS) / sizeof(Step)},
    {"berserkers_and_towers", {15, 25, 30, 25, 5}, 30, ISENGARD_RAIDERS, sizeof(ISENGARD_RAIDERS) / sizeof(Step)},
};

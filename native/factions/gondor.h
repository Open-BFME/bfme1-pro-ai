// Gondor. Openings, times and shares: reports of 243 ranked games (docs/replays.md): Farm, Forge, two flags, Stable at 2:05, Knights;
// research from 7:00; heroes at 6:30 and 12:00; engines from 15:00.
static const Breed GONDOR_BREEDS[] = {
    {"GondorFighterHorde", R_LINE, "GondorArcherHorde"},
    {"GondorTowerShieldGuardHorde", R_SPEAR, "GondorArcherHorde"},
    {"GondorArcherHorde", R_SHOOT, 0},
    {"GondorRangerHorde", R_SHOOT, 0},
    {"GondorKnightHorde", R_RIDE, 0},
    {"GondorTrebuchet", R_ENGINE, 0},
};
static const int GONDOR_FLOORS[] = {30, 15, 10};
static const char *const GONDOR_FARMS[] = {"GondorForge", "GondorFarm", 0};
static const char *const GONDOR_PLOTS[] = {"Command_UnpackEconomyPlot", 0}, *const GONDOR_PLOT_HOUSES[] = {"GondorFarmMultiplayer", 0};
static const Power GONDOR_POWERS[] = {
    {"SCIENCE_Heal", "SpellBookHeal", MEND_MEN, 150, 500},
    {"SCIENCE_ElvenWood", "SpellBookElvenWood", GROVE, 190, 600},
    {"SCIENCE_RangersAllies", "SpellBookRangerAllies", CALL, 100, 700},
    {"SCIENCE_GandalftheWhite", "SpellBookGandalftheWhite", LASTING, 0, 0},
    {"SCIENCE_RohanAllies", "SpellBookRohanAllies", CALL, 110, 900},
    {"SCIENCE_EagleAllies", "SpellBookEagleAllies", CALL, 100, 900},
    {"SCIENCE_ArmyoftheDead", "SpellBookArmyoftheDead", CALL, 200, 1500},
};
// Knights first, then Soldiers with Archers behind them carry the fight and the Knights ride round it.
static const Step GONDOR_RIDERS[] = {
    {HIRE, "RohanPippin", 1, 0},
    {BUILD, "GondorFarm", 1, 0}, {BUILD, "GondorForge", 1, 0}, {BUILD, "GondorFarm", 2, 0},
    {BUILD, "GondorStable", 1, 450},
    {TRAIN, "GondorKnightHorde", 2, 0},
    {BUILD, "GondorBarracks", 1, 900}, {TRAIN, "GondorFighterHorde", 3, 0},
    {BUILD, "GondorWell", 1, 1200}, {BUILD, "GondorArcherRange", 1, 1200}, {TRAIN, "GondorArcherHorde", 2, 0},
    {BUILD, "GondorForge", 2, 1200}, {BUILD, "GondorForge", 3, 1700},
    {MUSTER, "", 9, 1500},
    {HIRE, "GondorBoromir", 1, 1900},
    {RESEARCH, "Upgrade_TechnologyGondorForgedBlades", 1, 2000}, {EQUIP, "Upgrade_GondorForgedBlades", 3, 0},
    {BUILD, "GondorForge", 4, 2200},
    {BUILD, "GondorWorkshop", 1, 2850}, {TRAIN, "GondorTrebuchet", 2, 0},
    {RESEARCH, "Upgrade_TechnologyGondorHeavyArmor", 1, 2400}, {EQUIP, "Upgrade_GondorHeavyArmor", 4, 0},
    {BUILD, "GondorForge", 5, 2700},
    {MUSTER, "", 13, 0},
    {RESEARCH, "Upgrade_TechnologyGondorKnightShield", 1, 0}, {EQUIP, "Upgrade_GondorKnightShield", 4, 0},
    {RESEARCH, "Upgrade_TechnologyGondorFireArrows", 1, 3300}, {EQUIP, "Upgrade_GondorFireArrows", 4, 0},
    {HIRE, "GondorFaramir", 1, 3600},
    {EQUIP, "Upgrade_GondorForgedBlades", 8, 0}, {EQUIP, "Upgrade_GondorHeavyArmor", 8, 0},
    {MUSTER, "", 17, 0},
    {HIRE, "GondorGandalf", 1, 3600},
    {TRAIN, "GondorTrebuchet", 4, 0},
    {EQUIP, "Upgrade_GondorHeavyArmor", 20, 0}, {EQUIP, "Upgrade_GondorForgedBlades", 20, 0}, {EQUIP, "Upgrade_GondorFireArrows", 20, 0},
    {RESEARCH, "Upgrade_TechnologyGondorBasicTraining", 1, 0},
    {MUSTER, "", 40, 0},
};
// Few Knights, and everything in their quality: blades, armour and shields by 10:00, heroes, more farms than any other plan; guards, rangers
// and engines late. This is what most top players do.
static const Step GONDOR_QUALITY[] = {
    {HIRE, "RohanPippin", 1, 0},
    {BUILD, "GondorFarm", 1, 0}, {BUILD, "GondorForge", 1, 0}, {BUILD, "GondorFarm", 2, 0},
    {BUILD, "GondorStable", 1, 450}, {TRAIN, "GondorKnightHorde", 2, 0},
    {BUILD, "GondorForge", 2, 1000}, {TRAIN, "GondorKnightHorde", 3, 1200},
    {BUILD, "GondorWell", 1, 1400}, {BUILD, "GondorForge", 3, 1500}, {MUSTER, "", 4, 1500},
    {RESEARCH, "Upgrade_TechnologyGondorForgedBlades", 1, 1900}, {EQUIP, "Upgrade_GondorForgedBlades", 3, 0},
    {BUILD, "GondorBarracks", 1, 2000}, {HIRE, "GondorBoromir", 1, 2000}, {BUILD, "GondorForge", 4, 2100},
    {RESEARCH, "Upgrade_TechnologyGondorHeavyArmor", 1, 2300}, {EQUIP, "Upgrade_GondorHeavyArmor", 3, 0},
    {MUSTER, "", 6, 2300},
    {RESEARCH, "Upgrade_TechnologyGondorKnightShield", 1, 2600}, {EQUIP, "Upgrade_GondorKnightShield", 4, 0},
    {BUILD, "GondorForge", 5, 2700}, {BUILD, "GondorArcherRange", 1, 2700},
    {EQUIP, "Upgrade_GondorForgedBlades", 6, 0}, {EQUIP, "Upgrade_GondorHeavyArmor", 6, 0},
    {MUSTER, "", 9, 3000},
    {HIRE, "GondorGandalf", 1, 3300},
    {BUILD, "GondorWorkshop", 1, 3300}, {TRAIN, "GondorTrebuchet", 2, 0},
    {HIRE, "GondorFaramir", 1, 3600},
    {RESEARCH, "Upgrade_TechnologyGondorBasicTraining", 1, 3900}, {RESEARCH, "Upgrade_TechnologyGondorFireArrows", 1, 3900}, {EQUIP, "Upgrade_GondorFireArrows", 4, 0},
    {MUSTER, "", 13, 0},
    {TRAIN, "GondorTrebuchet", 4, 0},
    {EQUIP, "Upgrade_GondorHeavyArmor", 20, 0}, {EQUIP, "Upgrade_GondorForgedBlades", 20, 0}, {EQUIP, "Upgrade_GondorKnightShield", 20, 0}, {EQUIP, "Upgrade_GondorFireArrows", 20, 0},
    {MUSTER, "", 40, 0},
};
// The same first two minutes, for nothing raids as well as two battalions of Knights; then foot: Tower Guards and Soldiers hold, Archers and
// Rangers behind them do the killing.
static const Step GONDOR_WALL[] = {
    {HIRE, "RohanPippin", 1, 0},
    {BUILD, "GondorFarm", 1, 0}, {BUILD, "GondorForge", 1, 0}, {BUILD, "GondorFarm", 2, 0},
    {BUILD, "GondorStable", 1, 450}, {TRAIN, "GondorKnightHorde", 2, 0},
    {BUILD, "GondorBarracks", 1, 800}, {TRAIN, "GondorFighterHorde", 3, 0},
    {BUILD, "GondorArcherRange", 1, 1100}, {TRAIN, "GondorArcherHorde", 2, 0},
    {BUILD, "GondorWell", 1, 1200}, {TRAIN, "GondorTowerShieldGuardHorde", 2, 0},
    {BUILD, "GondorForge", 2, 1200}, {BUILD, "GondorForge", 3, 1700},
    {MUSTER, "", 10, 1200},
    {HIRE, "GondorFaramir", 1, 1900},
    {RESEARCH, "Upgrade_TechnologyGondorFireArrows", 1, 2000}, {EQUIP, "Upgrade_GondorFireArrows", 4, 0},
    {BUILD, "GondorWorkshop", 1, 2700}, {TRAIN, "GondorTrebuchet", 2, 0},
    {RESEARCH, "Upgrade_TechnologyGondorHeavyArmor", 1, 2400}, {EQUIP, "Upgrade_GondorHeavyArmor", 5, 0},
    {BUILD, "GondorForge", 5, 2700},
    {MUSTER, "", 14, 0},
    {RESEARCH, "Upgrade_TechnologyGondorForgedBlades", 1, 3000}, {EQUIP, "Upgrade_GondorForgedBlades", 4, 0},
    {HIRE, "GondorBoromir", 1, 3000},
    {MUSTER, "", 18, 0},
    {HIRE, "GondorGandalf", 1, 3900},
    {TRAIN, "GondorTrebuchet", 4, 0},
    {EQUIP, "Upgrade_GondorHeavyArmor", 20, 0}, {EQUIP, "Upgrade_GondorFireArrows", 20, 0}, {EQUIP, "Upgrade_GondorForgedBlades", 20, 0},
    {MUSTER, "", 40, 0},
};
static const int GONDOR_FEW_ON_FOOT[] = {15, 10, 40}, GONDOR_HALF[] = {25, 15, 20};
static const Strategy GONDOR_STRATEGIES[] = {
    //                 Soldiers Guards Archers Rangers Knights
    {"riders_and_foot", {20, 10, 25, 5, 40}, 35, GONDOR_RIDERS, sizeof(GONDOR_RIDERS) / sizeof(Step), GONDOR_HALF},
    {"shield_wall", {25, 25, 25, 15, 10}, 35, GONDOR_WALL, sizeof(GONDOR_WALL) / sizeof(Step), 0, ""},
    {"knights_and_quality", {5, 15, 10, 10, 60}, 25, GONDOR_QUALITY, sizeof(GONDOR_QUALITY) / sizeof(Step), GONDOR_FEW_ON_FOOT},
};

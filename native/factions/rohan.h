// Rohan. From the reports of 243 ranked games (docs/replays.md): Farm, Farm, two flags, Stable at 2:05, Rohirrim at once (three quarters of the army
// by 5:00); Eomer at 6:20, Theoden at 8:20, the Armoury at 7:00 and half of all gold into heroes, research and upgrades from then on; horse archers
// and Yeomen from 10:00. Peasants come from the Farms, so no Barracks. Rohan has no workshop: Treebeard, hired in the keep, and the Ents open castles.
static const Breed ROHAN_BREEDS[] = {
    {"RohanPeasantHorde", R_LINE, "RohanArcherHorde"},
    {"RohanArcherHorde", R_SHOOT, 0},
    {"RohanElvenWarriorHorde", R_SHOOT, 0},
    {"RohanRohirrimHorde", R_RIDE, 0},
    {"RohanRohirrimArcherHorde", R_RIDE | R_SHOOT, 0},
};
static const int ROHAN_FLOORS[] = {10, 10, 20};
static const char *const ROHAN_FARMS[] = {"RohanFarm", 0};
static const char *const ROHAN_PLOTS[] = {"RohanFarmMultiplayer", 0}, *const ROHAN_PLOT_HOUSES[] = {"RohanFarmMultiplayer", 0};
static const Power ROHAN_POWERS[] = {
    {"SCIENCE_Draft", "SpellBookDraft", RAISE, 0, 1, "RohanPeasantHorde", "Upgrade_Drafted"},
    {"SCIENCE_Heal", "SpellBookHeal", MEND_MEN, 150, 500},
    {"SCIENCE_ElvenWood_Rohan", "SpellBookElvenWoodRohan", GROVE, 190, 600},
    {"SCIENCE_ElvenAllies", "SpellBookElvenAllies", CALL, 100, 700},
    {"SCIENCE_EntAllies", "SpellBookEntAllies", CALL, 100, 900},
    {"SCIENCE_Anduril", "SpellBookAnduril", LASTING, 0, 0},
    {"SCIENCE_ArmyoftheDead", "SpellBookArmyoftheDead", CALL, 200, 1500},
};
// What most of them play: Rohirrim ride down whatever is soft, Eomer and Theoden with them; quality instead of numbers.
static const Step ROHAN_RIDERS[] = {
    {HIRE, "RohanMerry", 1, 0},
    {BUILD, "RohanFarm", 2, 0}, {TRAIN, "RohanPeasantHorde", 3, 200},
    {BUILD, "RohanStable", 1, 450},
    {TRAIN, "RohanRohirrimHorde", 3, 450}, {TRAIN, "RohanPeasantHorde", 4, 900},
    {BUILD, "RohanFarm", 3, 1000}, {BUILD, "RohanWell", 1, 1300},
    {MUSTER, "", 8, 1300}, {FORTIFY, "RohanSentryTower", 2, 1300},
    {HIRE, "RohanEomer", 1, 1600},
    {BUILD, "RohanArmory", 1, 1950},
    {HIRE, "RohanTheoden", 1, 2000}, {HIRE, "RohanTreeBerd", 1, 2400},
    {RESEARCH, "Upgrade_TechnologyRohanForgedBlades", 1, 2400}, {EQUIP, "Upgrade_RohanForgedBlades", 3, 2400}, {FORTIFY, "RohanSentryTower", 4, 2400},
    {BUILD, "RohanFarm", 5, 2400}, {BUILD, "RohanArcherRange", 1, 2700},
    {RESEARCH, "Upgrade_TechnologyRohanHeavyArmor", 1, 2600}, {EQUIP, "Upgrade_RohanHeavyArmor", 4, 2700},
    {MUSTER, "", 10, 2700},
    {RESEARCH, "Upgrade_TechnologyRohanHorseShield", 1, 2700}, {EQUIP, "Upgrade_RohanHorseShield", 4, 2700},
    {RESEARCH, "Upgrade_TechnologyRohanBasicTraining", 1, 3300}, {EQUIP, "Upgrade_RohanBasicTraining", 4, 3300},
    {MUSTER, "", 13, 3300},
    {HIRE, "GondorAragornMP", 1, 3900},
    {RESEARCH, "Upgrade_TechnologyRohanFireArrows", 1, 3900}, {EQUIP, "Upgrade_RohanFireArrows", 4, 3900},
    {EQUIP, "Upgrade_RohanHeavyArmor", 20, 3900}, {EQUIP, "Upgrade_RohanForgedBlades", 20, 3900}, {EQUIP, "Upgrade_RohanHorseShield", 20, 3900}, {EQUIP, "Upgrade_RohanFireArrows", 20, 3900},
    {HIRE, "RohanEowyn", 1, 4800}, {HIRE, "RohanLegolas", 1, 5400}, {HIRE, "RohanGimli", 1, 6000}, {EQUIP, "Upgrade_RohanBasicTraining", 20, 5400},
    {MUSTER, "", 40, 1300},
};
// Against foot, above all Isengard's: two battalions of Rohirrim for the farms, then drafted peasants with Yeomen among them, Elves behind.
static const Step ROHAN_FOOT[] = {
    {HIRE, "RohanMerry", 1, 0},
    {BUILD, "RohanFarm", 2, 0}, {TRAIN, "RohanPeasantHorde", 3, 200},
    {BUILD, "RohanStable", 1, 450}, {TRAIN, "RohanRohirrimHorde", 2, 450},
    {BUILD, "RohanArcherRange", 1, 900}, {TRAIN, "RohanArcherHorde", 3, 900}, {TRAIN, "RohanPeasantHorde", 4, 900},
    {BUILD, "RohanFarm", 3, 1000}, {BUILD, "RohanWell", 1, 1400},
    {MUSTER, "", 11, 1300}, {FORTIFY, "RohanSentryTower", 2, 1300},
    {HIRE, "RohanTheoden", 1, 1950}, {HIRE, "RohanTreeBerd", 1, 2400},
    {BUILD, "RohanArmory", 1, 2200},
    {RESEARCH, "Upgrade_TechnologyRohanForgedBlades", 1, 2400}, {EQUIP, "Upgrade_RohanForgedBlades", 3, 2400}, {FORTIFY, "RohanSentryTower", 4, 2400},
    {BUILD, "RohanFarm", 4, 2400},
    {RESEARCH, "Upgrade_TechnologyRohanHeavyArmor", 1, 2600}, {EQUIP, "Upgrade_RohanHeavyArmor", 5, 2600},
    {MUSTER, "", 14, 2600},
    {RESEARCH, "Upgrade_TechnologyRohanFireArrows", 1, 2800}, {EQUIP, "Upgrade_RohanFireArrows", 4, 2800},
    {MUSTER, "", 16, 3000},
    {HIRE, "RohanLegolas", 1, 3900},
    {EQUIP, "Upgrade_RohanFireArrows", 20, 3900}, {EQUIP, "Upgrade_RohanHeavyArmor", 20, 3900}, {EQUIP, "Upgrade_RohanForgedBlades", 20, 3900},
    {HIRE, "RohanEomer", 1, 4500}, {HIRE, "GondorAragornMP", 1, 5400}, {HIRE, "RohanEowyn", 1, 5400}, {HIRE, "RohanGimli", 1, 6000},
    {RESEARCH, "Upgrade_TechnologyRohanBasicTraining", 1, 5400}, {EQUIP, "Upgrade_RohanBasicTraining", 20, 5400},
    {MUSTER, "", 40, 1300},
};
// Few men and many heroes, each beside a battalion or two; horse archers shoot what the heroes hold; Treebeard early, so castles open early.
static const Step ROHAN_HEROES[] = {
    {HIRE, "RohanMerry", 1, 0},
    {BUILD, "RohanFarm", 2, 0}, {TRAIN, "RohanPeasantHorde", 3, 200},
    {BUILD, "RohanStable", 1, 450}, {TRAIN, "RohanRohirrimHorde", 2, 450},
    {BUILD, "RohanFarm", 3, 1000}, {TRAIN, "RohanPeasantHorde", 3, 1000},
    {HIRE, "RohanEomer", 1, 1500}, {BUILD, "RohanWell", 1, 1300},
    {MUSTER, "", 6, 1300}, {FORTIFY, "RohanSentryTower", 2, 1300},
    {HIRE, "RohanTheoden", 1, 1950},
    {BUILD, "RohanFarm", 5, 2100},
    {HIRE, "RohanTreeBerd", 1, 2400},
    {BUILD, "RohanArmory", 1, 2500},
    {MUSTER, "", 8, 2400}, {FORTIFY, "RohanSentryTower", 4, 2400},
    {RESEARCH, "Upgrade_TechnologyRohanHeavyArmor", 1, 2700}, {EQUIP, "Upgrade_RohanHeavyArmor", 3, 2700},
    {HIRE, "GondorAragornMP", 1, 3000},
    {RESEARCH, "Upgrade_TechnologyRohanForgedBlades", 1, 3000}, {EQUIP, "Upgrade_RohanForgedBlades", 3, 3000},
    {BUILD, "RohanArcherRange", 1, 3000},
    {MUSTER, "", 11, 3000},
    {HIRE, "RohanLegolas", 1, 3600},
    {RESEARCH, "Upgrade_TechnologyRohanFireArrows", 1, 3900}, {EQUIP, "Upgrade_RohanFireArrows", 3, 3900},
    {HIRE, "RohanEowyn", 1, 4500}, {HIRE, "RohanGimli", 1, 5100},
    {EQUIP, "Upgrade_RohanHeavyArmor", 20, 5100}, {EQUIP, "Upgrade_RohanFireArrows", 20, 5100}, {EQUIP, "Upgrade_RohanForgedBlades", 20, 5100},
    {MUSTER, "", 40, 1300},
};
static const Strategy ROHAN_STRATEGIES[] = {
    //            Peasants Yeomen Elves Rohirrim Horse archers
    {"horse_lords", {15, 10, 15, 50, 10}, 45, ROHAN_RIDERS, sizeof(ROHAN_RIDERS) / sizeof(Step), 0, "Gondor 1,Isengard 1,Mordor 1"},
    {"peasants_and_elves", {25, 25, 20, 30, 0}, 50, ROHAN_FOOT, sizeof(ROHAN_FOOT) / sizeof(Step), 0, "Gondor 1,Rohan 1"},
    {"heroes_and_ents", {15, 10, 15, 40, 20}, 35, ROHAN_HEROES, sizeof(ROHAN_HEROES) / sizeof(Step), 0, "Rohan 1,Isengard 1,Mordor 1"},
};

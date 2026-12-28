// Every behaviour, from the highest priority to the lowest. They run in this order, and a claim yields only to a higher
// priority. Last column: on unless BFME_BRAIN says otherwise.
#include "wish.cpp"
#include "save_the_hurt.cpp"
#include "hunters.cpp"
#include "nazgul.cpp"
#include "gandalf.cpp"
#include "glorious_charge.cpp"
#include "leaders.cpp"
#include "cavalry.cpp"
#include "siege.cpp"
#include "berserkers.cpp"
#include "stones.cpp"
#include "archers.cpp"
#include "pikes.cpp"
#include "shields.cpp"
#include "army.cpp"
#include "drummers.cpp"
#include "mumakil.cpp"
#include "trolls.cpp"
#include "home_guard.cpp"
#include "plots.cpp"                                        // after army.cpp: uses its helpers
#include "../general/general.cpp"                          // after army.cpp, plots.cpp and cavalry.cpp: uses their helpers
#include "stone_throwers.cpp"                              // after general.cpp: goes with his army
#include "claimers.cpp"
#include "home_line.cpp"
#include "half_built.cpp"
#include "counter_fire.cpp"
#include "watch.cpp"
#include "drill.cpp"

static const Behaviour LIST[] = {
    {"save_the_hurt", save_the_hurt, 90, 0},
    {"hunters", hunters, 80, 1},
    {"nazgul", nazgul, 80, 1},
    {"gandalf", gandalf, 75, 1},
    {"glorious_charge", glorious_charge, 75, 0},
    {"stone_throwers", stone_throwers, 72, 1},
    {"leaders", leaders, 70, 1},
    {"drummers", drummers, 70, 1},
    {"cavalry", cavalry, 60, 1},
    {"mumakil", mumakil, 60, 1},
    {"siege", siege, 55, 1},
    {"berserkers", berserkers, 55, 1},
    {"stones", stones, 55, 1},
    {"pikes", pikes, 50, 1},
    {"shields", shields, 50, 1},
    {"archers", archers, 50, 0},
    {"trolls", trolls, 45, 1},
    {"half_built", half_built, 45, 1},
    {"plots", plots, 43, 1},
    {"home_guard", home_guard, 42, 1},
    {"home_line", home_line, 41, 0},
    {"army", army, 40, 1},
    {"general", general, 40, 1},
    {"claimers", claimers, 30, 1},
    {"counter_fire", counter_fire, 20, 0},
    {"watch", watch, 0, 0},
    {"drill", drill, 0, 0},
};

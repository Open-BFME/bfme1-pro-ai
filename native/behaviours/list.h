// Every behaviour, from the highest priority to the lowest. They run in this order, and a claim yields only to a higher
// priority. Last column: on unless BFME_BRAIN says otherwise.
#include "save_the_hurt.cpp"
#include "counter_fire.cpp"
#include "watch.cpp"
#include "drill.cpp"

static const Behaviour LIST[] = {
    {"save_the_hurt", save_the_hurt, 80, 0},
    {"counter_fire", counter_fire, 20, 0},
    {"watch", watch, 0, 0},
    {"drill", drill, 0, 0},
};

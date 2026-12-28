// The general: owns a player from the first second to the last. The scripts of that player rest (rule() in brain.cpp).
#include "general.h"
#include "../factions/gondor.h"
#include "../factions/isengard.h"
#include "../factions/rohan.h"
#include "../factions/mordor.h"
#define FACTION(side, F, scout, post, keeps_shares, heroes_count, plays) {side, F##_BREEDS, sizeof(F##_BREEDS) / sizeof(Breed), F##_FARMS, F##_PLOTS, F##_PLOT_HOUSES, post, F##_FLOORS, scout, F##_POWERS, sizeof(F##_POWERS) / sizeof(Power), F##_STRATEGIES, sizeof(F##_STRATEGIES) / sizeof(Strategy), keeps_shares, heroes_count, plays}
static const Faction FACTIONS[] = {
    FACTION("Gondor", GONDOR, "RohanPippin", "Command_UnpackOutpost", 0, 0, 1),
    FACTION("Isengard", ISENGARD, 0, "Command_UnpackOutpost", 0, 1, 0),
    FACTION("Rohan", ROHAN, "RohanMerry", "Command_UnpackOutpost", 1, 1, 1),
    FACTION("Mordor", MORDOR, 0, "Command_UnpackOutpost", 1, 1, 1),
};
static int throws_stones(const Unit *u);                    // behaviours/stone_throwers.cpp
static int throws_stones(const char *name);
#include "memory.cpp"
#include "mix.cpp"
#include "economy.cpp"
#include "squads.cpp"
#include "goals.cpp"
#include "powers.cpp"

// A saved game holds script counters and nothing else of ours: that the general owns this player, his strategy, and which houses have done their work
static const char *const OWNED = "nx_General", *const STRATEGY = "nx_Strategy", *const SPENT = "nx_Spent";
static int draws(const Strategy *s, const char *side) {      // tickets in the draw for the opening. Side "": we do not know whom we face, then as many as against anybody
    int most = 0;
    if (!s->draws) return 1;
    for (const char *a = s->draws; *a;) {
        int i = 0, same;
        while (side[i] && (a[i] | 32) == (side[i] | 32)) ++i;            // whatever the capitals
        same = i && !side[i] && a[i] == ' ';
        while (*a != ' ') ++a;
        if (same) return a[1] - '0';
        if (a[1] - '0' > most) most = a[1] - '0';
        a += a[2] ? 3 : 2;
    }
    return *side ? 0 : most;
}
static int opening(const Faction *f, const char *side, int any) {        // one of the strategies a match may start with
    int n = 0, i;
    for (i = 0; i < f->strategy_count; ++i) n += draws(&f->strategies[i], side);
    for (any %= n, i = 0; any >= draws(&f->strategies[i], side); ++i) any -= draws(&f->strategies[i], side);
    return i;
}
static const char *faces(const General *g) {                 // the side of the nearest enemy; "" if he took a random one and nobody is told
    const char *side = "";
    float x, y, least_ = 1e9f;
    for (int i = 0; i < MOST_PLAYERS && random_is_shown(); ++i) if (is_enemy_player(i) && base_of(i, &x, &y) && gap(x, y, g->home_x, g->home_y) < least_) { least_ = gap(x, y, g->home_x, g->home_y); side = faction(i); }
    return side;
}
// The one place that decides whom the general leaves to the scripts, and why; 0: he plays. Asked in the first second about what every machine
// knows alike, and once more after loading, about the same match
static const char *left_to_the_scripts(const Faction *f) {
    if (!may_rule()) return "the test runner wants it";
    if (!f->plays) return "they still play this faction better";
    if (human_ally()) return "a human is his ally, and the general does not answer beacons yet";
    return 0;
}
static int take_over(General *g) {                           // 1 + the faction, -1: the scripts keep him, 0: not yet
    enum { FIRST_MINUTE = 300 };
    for (int i = 0; i < sizeof(FACTIONS) / sizeof(FACTIONS[0]); ++i) {
        if (!same_text(faction(me()), FACTIONS[i].side)) continue;
        const char *because = left_to_the_scripts(&FACTIONS[i]);
        if (because) { why("stays_out", because, 0, 0, 0, 0); return -1; }
        int loaded = counter(OWNED) == 1;
        if (!loaded && frame() > FIRST_MINUTE) { why("stays_out", "not at the start of the match, and the scripts have played so far", frame(), 0, 0, 0); return -1; }
        if (!honest()) return loaded ? -1 : 0;               // his bonuses for Hard are still on
        if (!base_of(me(), &g->home_x, &g->home_y)) {        // he has none yet, or it was in ruins when the game was saved
            if (!loaded) return 0;
            g->home_x = (float)counter("nx_HomeX"); g->home_y = (float)counter("nx_HomeY");
        }
        const char *plan = test_setting("BFME_PLAN");
        int strategy = loaded ? counter(STRATEGY) : opening(&FACTIONS[i], faces(g), whole(g->home_x + g->home_y) + map_seed());
        for (int k = 0; plan && k < FACTIONS[i].strategy_count; ++k) if (listed(plan, FACTIONS[i].strategies[k].name)) strategy = k;
        if (match_table.magic[0] != 'M' || match_table.magic[7] != 'S') fatal("the exe has no table of matchups: patch.py puts it in");
        g->strategy = strategy; g->spent = loaded ? counter(SPENT) : 0;
        rule();
        set_counter(OWNED, 1); set_counter(STRATEGY, strategy);
        why("takes_over", FACTIONS[i].strategies[strategy].name, loaded, strategy, whole(g->home_x), whole(g->home_y));
        return i + 1;
    }
    return -1;
}
static void think_again(General *g, const Faction *f) {      // is another strategy clearly better against what we have seen?
    enum { EARLIEST = 1500, EVERY = 1200, ENOUGH_SEEN = 1500 };
    static const float CLEARLY = 1.25f;
    if (test_setting("BFME_PLAN")) return;                   // a comparison of strategies wants each to the end
    if (frame() < EARLIEST || frame() - g->switched < EVERY || his_army(g) < ENOUGH_SEEN) return;
    float now_ = fit_of(g, f, &f->strategies[g->strategy]), best = now_ * CLEARLY;
    int to = g->strategy;
    for (int i = 0; i < f->strategy_count; ++i) { float v = fit_of(g, f, &f->strategies[i]); if (v > best) { best = v; to = i; } }
    g->switched = frame();
    if (to == g->strategy) return;
    why("changes_strategy", f->strategies[to].name, whole(now_ * 100), whole(best * 100), his_army(g), 0);
    g->strategy = to; set_counter(STRATEGY, to);
}
static void tell(General *g, const Faction *f, const Strategy *s) {   // the army by breed, every 50 seconds: have, wanted in percent
    float share[MOST_BREEDS];
    int have[MOST_BREEDS];
    if (frame() % 250 >= 5) return;
    battalions(f, have); wanted_shares(g, f, s, share);
    for (int i = 0; i < f->breed_count; ++i) why("army", f->breeds[i].name, have[i], whole(share[i]), his_army(g), money());
}
static void general() {
    General *g = mine();
    if (g->faction == 0) g->faction = take_over(g);
    if (g->faction <= 0) return;
    const Faction *f = &FACTIONS[g->faction - 1];
    float x, y;
    int stands_ = base_of(me(), &x, &y);
    if (stands_) { g->home_x = x; g->home_y = y; }
    if (!stands_ && frame() % 50 < 5 && men_near(g->home_x, g->home_y, 300, ENEMY, ARMY) <= 10) rebuild_keep();
    if (stands_ == (g->keep_fell != 0)) { why(stands_ ? "keep_stands_again" : "keep_fell", "", money(), 0, 0, 0); g->keep_fell = stands_ ? 0 : frame(); }
    set_counter("nx_HomeX", whole(g->home_x)); set_counter("nx_HomeY", whole(g->home_y));   // what army.cpp's helpers read
    remember_men(g); remember_houses(g);
    think_again(g, f);
    const Strategy *s = &f->strategies[g->strategy];
    if (!test_setting("BFME_NO_ECONOMY")) economy(g, f, s);   // in the arena
    set_counter(SPENT, g->spent);
    goals(g, f);
    powers(g, f);
    tell(g, f, s);
}

// g++ -std=c++17 -O1 -w -ffunction-sections -fdata-sections -Wl,--gc-sections bench/test_general.cpp -o build/test_general && build/test_general
// The general's arithmetic in a small made-up world: army mix, plots, memory, the 650 rule, and that the faction files are complete.
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <string>
#include <vector>
#define __declspec(x)
#include "../native/brain.h"
static int same_text(const char *a, const char *b) { return !strcasecmp(a, b); }
static int contains(const char *s, const char *part) { return std::strstr(s, part) != nullptr; }
static int listed(const char *names, const char *name) { return !std::strcmp(names, name); }
static void fatal(const char *why_) { std::printf("fatal: %s\n", why_); std::abort(); }
struct Behaviour { const char *name; void (*think)(); int priority, on; };
#include "../native/behaviours/list.h"

// ---- The world
static std::vector<Unit> world;
static std::map<int, Note> notes;
static int now = 3000, gold = 100000;
static std::vector<std::pair<int, std::string>> orders;       // what was bought where
static struct { const char *name; float x, y; } flags[] = {{"CastleFlagNE", 0, 0}, {"CastleFlagSW", 4000, 0}, {"OutpostFlag", 2000, 2000}, {"EconomyPlotFlagMuliplayer", 1000, 0}};
static float sight_x = 1e9f, sight_y = 1e9f, sight = 0;
int me() { return 1; }
int frame() { return now; }
Unit *next(Unit *u, int sides, int kinds) { for (u = u ? u + 1 : world.data(); u < world.data() + world.size(); ++u) if (u->side & sides && u->kind & kinds) return u; return nullptr; }
Unit *unit(int id) { for (Unit &u : world) if (u.id == id && id) return &u; return nullptr; }
float distance(const Unit *u, float x, float y) { return std::hypot(u->x - x, u->y - y); }
float distance(const Unit *u, const Unit *v) { return distance(u, v->x, v->y); }
Unit *nearest(float x, float y, float r, int sides, int kinds) { Unit *best = nullptr; for (Unit *u = nullptr; (u = next(u, sides, kinds));) if (distance(u, x, y) <= r) { r = distance(u, x, y); best = u; } return best; }
int men_near(float x, float y, float r, int sides, int kinds) { int n = 0; for (Unit *u = nullptr; (u = next(u, sides, kinds));) if (distance(u, x, y) <= r) n += u->men; return n; }
int named(const Unit *u, const char *s) { return contains(u->name, s); }
int whole(float v) { return std::lround(v); }
float root(float v) { return std::sqrt(v); }
int reachable(const Unit *, float, float) { return 1; }
int visible(float x, float y) { return std::hypot(x - sight_x, y - sight_y) < sight; }
int base_of(int p, float *x, float *y) { if (p != 1 && p != 2) return 0; *x = p == 1 ? 0 : 4000; *y = 0; return 1; }
const char *site(int i, float *x, float *y) { if (i >= 4) return nullptr; *x = flags[i].x; *y = flags[i].y; return flags[i].name; }
Note *note(const Unit *u) { return &notes[u->id]; }
int money() { return gold; }
static int room = 0;                                         // of 300 command points in use
int command_points() { return room; }
int command_point_limit() { return 300; }
int list_price(const Unit *) { return 100; }
static int human = 0;
int human_ally() { return human; }
int may_rule() { return 1; }
void say(const char *, const Unit *, int, int) {}
void why(const char *, const char *, int, int, int, int) {}
int finished(const Unit *) { return 1; }
const char *making(const Unit *, int) { return nullptr; }
const char *offer(const Unit *u, int i) { return named(u, "Armory") && i == 0 ? "Upgrade_TechnologyIsengardHeavyArmor" : nullptr; }
static const char *absent = "";                                // a house this map does not sell
int sale(const Unit *u, const char *what) { return u->kind & PLOT ? (same_text(what, absent) ? NOT_SOLD_HERE : FOR_SALE) : named(u, "Armory") ? HAVE_IT : NOT_SOLD_HERE; }
int price(const Unit *, const char *) { return 100; }
int buy(Unit *u, const char *what) { if (!(u->kind & PLOT)) return 0; static std::vector<std::string> kept; kept.reserve(500); kept.push_back(what); u->name = kept.back().c_str(); u->kind = BUILDING; gold -= 100; orders.push_back({u->id, what}); return 1; }
int sell(Unit *u) { u->kind = PLOT; u->name = "Plot"; return 1; }

static Unit &put(const char *name, int side, int kind, float x, float y, int men = 5) {
    static int id = 100;
    Unit u; std::memset(&u, 0, sizeof u);
    u.id = ++id; u.name = name; u.side = side; u.kind = kind; u.x = x; u.y = y; u.men = u.full = men; u.health = 1; u.hp = 100.0f * men; u.player = side == OWN ? 1 : 2;
    world.reserve(4000); world.push_back(u);
    return world.back();
}
static void numbers() {                                      // a made-up table: spears beat riders, riders beat shooters, shooters beat the line
    std::memcpy(match_table.magic, "MATCHUPS", 8);
    auto group = [](const char *n) { return contains(n, "Knight") || contains(n, "Rohirrim") || contains(n, "Warg") ? 0 : contains(n, "Pike") || contains(n, "TowerShield") || contains(n, "Easterling") ? 1 : contains(n, "Archer") || contains(n, "Ranger") || contains(n, "Crossbow") || contains(n, "Elven") ? 2 : 3; };
    static const int BEATS[4][4] = {{0, -32, 24, 0}, {32, 0, -8, -16}, {-24, 8, 0, 16}, {0, 16, -16, 0}};
    for (int a = 0; a < SORTS_KNOWN; ++a) { match_table.cost[a] = 300; match_table.men[a] = 5; for (int b = 0; b < SORTS_KNOWN; ++b) match_table.match[a][b] = BEATS[group(SORT_NAMES[a])][group(SORT_NAMES[b])]; }
}
static float share_of(const Faction &f, const float *share, int role) { float s = 0; for (int i = 0; i < f.breed_count; ++i) if (f.breeds[i].role & role) s += share[i]; return s; }

int main() {
    numbers();
    General *g = mine();
    float share[MOST_BREEDS], before[MOST_BREEDS];
    for (const Faction &f : FACTIONS) {
        // ---- The faction file is complete
        std::map<int, std::string> bits;
        assert(f.strategy_count >= 2 && f.breed_count <= MOST_BREEDS);
        // Against everybody, and when we do not know whom, there is a strategy to open with, and one that is never drawn is not
        for (int k = 0; k <= sizeof(FACTIONS) / sizeof(FACTIONS[0]); ++k) for (int any = 0; any < 50; ++any) { const char *his = k ? FACTIONS[k - 1].side : ""; assert(draws(&f.strategies[opening(&f, his, any)], his) > 0); }
        for (int i = 0; i < f.breed_count; ++i) { assert(sort_named(f.breeds[i].name) >= 0); if (f.breeds[i].partner) assert(breed_of(&f, f.breeds[i].partner) >= 0); }
        for (int k = 0; k < f.strategy_count; ++k) {
            const Strategy &s = f.strategies[k];
            int sum = 0, heroes = 0, research = 0, equip = 0, engines_ = 0, last = 0, roles = 0, riders = 0;
            for (int i = 0; i < f.breed_count; ++i) { sum += s.shares[i]; if (s.shares[i]) { roles |= f.breeds[i].role; engines_ += (f.breeds[i].role & R_BREACH) != 0; } riders |= f.breeds[i].role & R_RIDE; }
            assert(sum == 100 && roles & (R_LINE | R_SPEAR) && roles & R_SHOOT && (roles & R_RIDE || !riders));
            for (int i = 0; i < s.count; ++i) {
                const Step &p = s.steps[i];
                heroes += p.kind == HIRE; engines_ += p.kind == HIRE && contains(p.what, "TreeBerd"); research += p.kind == RESEARCH; equip += p.kind == EQUIP;
                if (p.kind == TRAIN) { assert(breed_of(&f, p.what) >= 0); engines_ += f.breeds[breed_of(&f, p.what)].role == R_ENGINE; }
                if (p.kind == MUSTER) { assert(p.many > last); last = p.many; }
                if (p.kind == BUILD) { std::string &who = bits[bit_of(p.what)]; assert(who.empty() || who == p.what); who = p.what; }
            }
            assert(heroes && research && equip && heroes + research >= 4 && engines_ && last >= WITHOUT_LIMIT);   // the last MUSTER leaves no gold idle

            // ---- The mix: what was scouted moves it, the floors hold, and a hundred purchases never make it one sort
            g->seen_count = 0;
            wanted_shares(g, &f, &s, before);
            for (int i = 0; i < 20; ++i) g->seen[i] = {1000 + i, sort_named("RohanRohirrimHorde"), CAVALRY, 600, now, 3000, 0};
            g->seen_count = 20;
            wanted_shares(g, &f, &s, share);
            if (share_of(f, before, R_SPEAR) > 0) assert(share_of(f, share, R_SPEAR) > share_of(f, before, R_SPEAR) * 1.1f);   // riders seen: more spears
            const int *floors = s.floors ? s.floors : f.floors;
            assert(share_of(f, share, R_SHOOT) >= floors[1] - 0.6f && share_of(f, share, R_RIDE) >= floors[2] - 0.6f && share_of(f, share, R_LINE | R_SPEAR) >= floors[0] - 0.6f);
            int have[MOST_BREEDS] = {0}, order[MOST_BREEDS];
            for (int n = 0; n < 100; ++n) { most_missed(g, &f, &s, have, order); assert(s.shares[order[0]]); ++have[order[0]]; }
            for (int i = 0; i < f.breed_count; ++i) assert(have[i] <= 70);

            // ---- Plots: a camp of six and a castle of nine. A hall, healing if the plan has it and something that earns all find room
            for (int plots_ : {6, 9}) {
                world.clear(); orders.clear(); gold = 100000; now = 3600; g->sold_at = 0; g->spent = 0; g->home_x = g->home_y = 0; g->keep_fell = 0;
                for (int i = 0; i < plots_; ++i) put("Plot", OWN, PLOT, 100.0f + i, 100);
                for (int i = 0; i < 4; ++i) put(f.plot_houses[0], OWN, BUILDING, 2000, 0);
                for (int t = 0; t < 400; ++t) { now += 5; for (int i = 0; i < s.count; ++i) if (now >= s.steps[i].from && s.steps[i].kind == BUILD && step_build(g, &f, &s, &s.steps[i]) == SAVE_FOR_IT) break; }
                int farms = 0, halls = 0, missing = 0;
                for (int i = 0; f.farms[i]; ++i) farms += count_of(f.farms[i]);
                for (const Unit &u : world) halls += u.kind == BUILDING && makes_troops(&u);
                std::map<std::string, int> wanted;
                for (int i = 0; i < s.count; ++i) if (s.steps[i].kind == BUILD && !is_one_of(s.steps[i].what, f.farms) && s.steps[i].from < 3600) wanted[s.steps[i].what] = std::max(wanted[s.steps[i].what], s.steps[i].many);
                for (int i = 0; i < s.count; ++i) if (s.steps[i].kind == RETIRE && s.steps[i].from < now && wanted.count(s.steps[i].what)) wanted[s.steps[i].what] = std::min(wanted[s.steps[i].what], s.steps[i].many);
                for (auto &w : wanted) missing += std::max(0, w.second - count_of(w.first.c_str())) * !(g->spent & bit_of(w.first.c_str()));
                std::printf("%s %-20s %d plots: farms %d, halls %d, wanted houses missing %d\n", f.side, s.name, plots_, farms, halls, missing);
                assert(farms >= 1 && halls >= 1 && missing <= (plots_ == 6 ? 2 : 0));
            }
        }
    }
    // ---- A house that no plot of this map sells is given up after one plot has been freed for it: no farm is sold and built again every 20 seconds
    for (const Faction &f : FACTIONS) for (int k = 0; k < f.strategy_count; ++k) {
        const Strategy &s = f.strategies[k];
        for (int i = 0; i < s.count; ++i) if (s.steps[i].kind == BUILD && !is_one_of(s.steps[i].what, f.farms)) absent = s.steps[i].what;
        world.clear(); gold = 100000; now = 5400; g->sold_at = 0; g->spent = 0; g->home_x = g->home_y = 0;
        for (int i = 0; i < 6; ++i) put("Plot", OWN, PLOT, 100.0f + i, 100);
        int built = 0;
        for (int t = 0; t < 600; ++t) { now += 5; size_t before = orders.size(); for (int i = 0; i < s.count; ++i) if (now >= s.steps[i].from && s.steps[i].kind == BUILD && step_build(g, &f, &s, &s.steps[i]) == SAVE_FOR_IT) break; built += orders.size() - before; }
        assert(g->spent & bit_of(absent) && built <= 12);
    }
    absent = "";
    // ---- Memory: a man out of sight is remembered where he was, counts less with time, and is forgotten; whoever vanishes before our eyes is dead
    world.clear(); g->seen_count = 0; now = 3000;
    put("RohanRohirrimHorde", ENEMY, CAVALRY | BATTALION, 3000, 0);
    remember_men(g); assert(g->seen_count == 1 && danger(g, 3000, 0, 500) == 300);
    world.clear(); now += 700; remember_men(g); assert(danger(g, 3000, 0, 500) > 200 && danger(g, 3000, 0, 500) < 300);
    now += 600; remember_men(g); assert(g->seen_count == 0);
    put("RohanRohirrimHorde", ENEMY, CAVALRY | BATTALION, 3000, 0); remember_men(g); world.clear(); sight_x = 3000; sight_y = 0; sight = 300; now += 5; remember_men(g); now += 15; remember_men(g);
    assert(danger(g, 3000, 0, 500) == 0);
    // ---- Near the command limit the dearer battalions come first
    {
        const Faction &f = FACTIONS[0];
        int dear = sort_named("GondorKnightHorde"), breed = breed_of(&f, "GondorKnightHorde");
        short was = match_table.cost[dear];
        g->seen_count = 0; match_table.cost[dear] = 800;
        wanted_shares(g, &f, &f.strategies[0], before); room = 250; wanted_shares(g, &f, &f.strategies[0], share); room = 0;
        assert(share[breed] > before[breed] * 1.2f);
        match_table.cost[dear] = was;
    }
    // ---- A dear battalion leaves a fight that goes badly about him, stays in a good one, and never leaves the own keep
    {
        world.clear(); sight = 0; g->home_x = g->home_y = 0; now = 4000;
        Unit &he = put("GondorKnightHorde", OWN, CAVALRY | BATTALION, 2000, 0); he.fighting = 5;
        assert(!leaves_fight(g, &he));                       // nobody there
        put("RohanRohirrimHorde", ENEMY, CAVALRY | BATTALION, 2050, 0);
        assert(!leaves_fight(g, &he));                       // one against one
        put("RohanRohirrimHorde", ENEMY, CAVALRY | BATTALION, 2060, 0);
        assert(leaves_fight(g, &he));
        he.x = 300; for (Unit &u : world) if (u.side == ENEMY) u.x = 320;
        assert(!leaves_fight(g, &he));
    }
    // ---- A raider goes for the farm where nobody is known to stand; a place where an army could do nothing is left alone for a while, once each
    {
        float x = 0, y = 0;
        world.clear(); g->seen_count = g->house_count = 0;
        for (int i = 0; i < MOST_SITES; ++i) g->looked[i] = g->barred[i] = 0;
        flags[3].x = 3000;                                   // his side of the middle
        Unit &he = put("GondorKnightHorde", OWN, CAVALRY | BATTALION, 2000, 0);
        assert(find_farm_to_burn(g, &he, RAID_A, gold_of(&he), &x, &y) && x == 3000);
        g->seen[g->seen_count++] = {999, sort_named("RohanPeasantHorde"), INFANTRY, 200, now, 3000, 50};
        assert(!find_farm_to_burn(g, &he, RAID_A, gold_of(&he), &x, &y));
        flags[3].x = 1000;
        for (int i = 0; i < 20; ++i) shun(3000, 0);
        assert(shunned(3000, 0) && !shunned(2000, 0) && g->shun_next == 1);
        now += GIVEN_UP + 5; assert(!shunned(3000, 0));
    }
    // ---- Two sound trolls open a castle, dying ones do not. An army stays before the gate while one of them strikes at it, leaves after a minute
    // in which nobody did, and comes back with one troll more or after five minutes
    {
        g->faction = 1; while (std::strcmp(FACTIONS[g->faction - 1].side, "Mordor")) ++g->faction;
        const Faction &f = FACTIONS[g->faction - 1];
        for (int i = 0; i < SHUNS; ++i) g->shun_until[i] = 0;
        world.clear(); now = 5000; g->held = g->held_until = 0;
        for (int i = 0; i < 2; ++i) put("MordorMountainTroll", OWN, MONSTER, 3000, 0, 1).health = 0.1f;
        assert(!can_open());
        for (Unit &u : world) u.health = 1;
        assert(can_open());
        Squad s = {}; s.x = 3500;
        int gate = put("RohanGateDoor", ENEMY, BUILDING, 3100, 0, 1).id, stays = 0;
        world[0].target = gate; world[0].fighting = 1;
        for (int i = 0; i < 200; ++i) { now += 5; assert(works_on_castle(&f, &s)); }
        world[0].fighting = 0;
        while (works_on_castle(&f, &s)) { now += 5; ++stays; }
        assert(stays >= 58 && stays <= 61 && shunned(3500, 0) && !can_open());
        put("MordorMountainTroll", OWN, MONSTER, 0, 0, 1); assert(can_open());
        world.pop_back(); now += 1505; assert(can_open());
        g->held_until = 0;
    }
    // ---- A farm that falls anyway is sold; one that somebody stands by is not
    {
        const Faction &f = FACTIONS[0];
        world.clear();
        Unit &farm = put(f.plot_houses[0], OWN, BUILDING, 1000, 0, 1); farm.health = 0.3f;
        put("RohanRohirrimHorde", ENEMY, CAVALRY | BATTALION, 1050, 0).target = farm.id;
        put("GondorKnightHorde", OWN, CAVALRY | BATTALION, 1100, 0);
        sell_the_lost(&f); assert(farm.kind == BUILDING);
        world[2].x = 3000; sell_the_lost(&f); assert(farm.kind == PLOT);
    }
    // ---- The scripts keep a faction that is switched off and everybody who has a human ally, and the log says why
    for (const Faction &f : FACTIONS) {
        assert(!left_to_the_scripts(&f) == (f.plays != 0));
        human = 1; assert(left_to_the_scripts(&f)); human = 0;
    }
    // ---- Nothing is called within 650 of a castle, camp, outpost or expansion; a farm's flag is no base
    assert(!in_the_field(600, 0, FIELD_RULE) && !in_the_field(2000, 1400, FIELD_RULE) && in_the_field(1000, 0, FIELD_RULE) && in_the_field(2000, 1000, FIELD_RULE));
    std::puts("test_general: all passed");
}

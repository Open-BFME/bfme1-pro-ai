// The general: one brain that owns a player of any faction. Who decides what: README.md, "The general". This file holds what a
// faction is made of (factions/NAME.h fills it in) and what the general remembers.
#include "sorts.h"

// ---- A faction, as data. Nothing in the core asks for a faction, unit, map or opponent by name.
enum Role { R_LINE = 1, R_SPEAR = 2, R_SHOOT = 4, R_RIDE = 8, R_ENGINE = 16, R_LONE = 32 /* fights as a single man */,
            R_APART = 64 /* a specialist leads it for good, no squad counts on it */, R_BREACH = 128 /* its blows open a gate */, R_FOOT = R_LINE | R_SPEAR | R_LONE };
struct Breed { const char *name; int role; const char *partner; };         // a sort of battalion, and with whom it joins into one
enum StepKind {
    BUILD,          // `many` of this house; one still going up counts
    FORTIFY,        // the same for a house with plots of its own, such as a tower
    TRAIN,          // `many` battalions of this sort, joined ones too. A sort with a share is left to the mix once the opening is over
    MUSTER,         // `many` battalions, their sorts chosen by the army mix
    HIRE,           // this hero; bought back when he falls
    RESEARCH,       // this technology
    EQUIP,          // this upgrade for `many` battalions
    RETIRE          // from then on only `many` of this house are wanted: the others make room when another house finds no plot
};
struct Step { StepKind kind; const char *what; int many, from; };          // from: the frame before which it does not count
enum { MOST_BREEDS = 8 };
struct Strategy {
    const char *name;
    int shares[MOST_BREEDS];                                 // percent of the army's gold for each breed
    int men_share;                                           // from the opening on, percent of all gold that goes into battalions; the rest makes them better
    const Step *steps; int count;
    const int *floors;                                       // this strategy's own instead of the faction's, or 0
    const char *draws;                                       // how often a match opens with it beside the others, by the enemy's side: "A 4,B 1", who is not named never; 0: once against anybody; "": never, for the scorecard found it clearly worse; a test or a change of strategy may still take it
};
enum Effect { MEND_MEN, HELP_MEN, HELP_HOUSES, SPY, GROVE /* helps whoever fights in it */, CALL /* somebody comes and fights */, LASTING /* needs no cast */,
              RAISE /* makes some of our men better for good */, WHOLE_ARMY /* all who fight, wherever they are */ };
struct Power { const char *science, *name; int effect; float radius; int least; const char *whom, *gives; };   // least: gold of the men it must reach. RAISE: battalions of `whom` that have not got the upgrade it `gives`
struct Faction {
    const char *side;
    const Breed *breeds; int breed_count;
    const char *const *farms;                                // houses that earn, in the order in which they are given up last
    const char *const *plot_buttons;                         // what a flag beside a mine or field sells
    const char *const *plot_houses;                          // the farms that stand there then
    const char *post_button;                                 // and an outpost's flag
    const int *floors;                                       // least percent of the army for line and spears, shooters, riders, whatever was scouted
    const char *scout;                                       // a cheap hero who takes flags, or 0
    const Power *powers; int power_count;                    // in the order of learning
    const Strategy *strategies; int strategy_count;
    int keeps_shares;                                        // 1: while the hall for what is missed is busy, the gold does more in the next step than in a battalion there are enough of, unless it lies idle; 0: his halls go on
    int heroes_count;                                        // 1: heroes beside an army count in its strength, up to the worth of its men, so it sets out and stands with fewer of them; 0: only the men count
    int plays;                                               // 0: the general leaves this faction to the scripts
};

// ---- What the general remembers. Everything else is read again from what stands on the map, so a loaded game goes on.
enum { MOST_SEEN = 256, MOST_HOUSES = 96, MOST_SITES = 160, MOST_ROLL = 128, SQUADS = 10, SHUNS = 8 };
struct Seen { int id, sort, kind, gold, at; float x, y; };   // a unit of the enemy: matchup sort or -1, worth, frame of the last look
struct Rolled { int id, squad, goal, mode, gold, joining; float x, y; const char *name; };
struct House { int id, kind, at, flags; float x, y; };
enum { H_TRAINS = 1, H_KEEP = 2, H_TOWER = 4, H_FARM = 8 };
// The pattern is what top players do in 159 games that were played back in the engine; the limits themselves are guesses, to be tuned. In percent
enum {
    RAID_DANGER = 30,       // of the raider's own worth: more than that may not be known to stand at a farm he goes for
    CALLS_WATCH = 120,      // of the worth of a few enemies at home: so much of ours goes for them
    CALLS_ALL = 40, KEEPS_ALL = 30,   // of our army's worth: from so many enemies at home on everybody comes back, and stays
    WAITS_FORWARD = 60,     // of his whole army as we know it: worth that much, ours waits out there
    PUSH_ODDS = 90,         // of his whole army as we know it: worth that much, ours goes for his base
    PUSH_FIT = 75,          // and is so healthy
    LEAVES_AT = 80, STAYS_AT = 120,   // odds about one battalion, ours to his: below the first he leaves a fight, below the second if he is worn
    WORN = 65, SPENT_MEN = 45,        // strength of a battalion: worn, and too weak to stay at any odds
    DEAR = 200              // gold: cheaper battalions are there to be used up
};
enum SquadNumber { ARMY_A = 1, ARMY_B, RAID_A, RAID_B, RAID_C, TAKE_A, TAKE_B, TAKE_C, WATCH /* throws out the few who come to our base or farms */ };   // 0: nobody's
enum Goal { NO_GOAL, G_GATHER, G_DEFEND, G_PUSH, G_RAID, G_TAKE };
enum Mode { M_WALK, M_FORM, M_FIGHT, M_BACK };
struct Squad { int goal, mode, since, goal_since, house, house_hp, house_at, wall_at, wall_seen, rest, men, gold, kind, vain, stood, detour, weight; float x, y, fx, fy, vx, vy, cx, cy; };   // where it goes; where the enemy it fights is; a detour it has begun; where it stands itself, and its weight in foot soldiers. wall_at: when somebody last worked on the way into the castle, wall_seen: when it last stood before it
struct General {
    int faction, strategy, switched, seen_count, house_count, science, sold_at, keep_fell, spent_men, spent_all, gate_shut, gate_at, hopeless, hopeless_until, spent, walled /* the last time a shut castle kept us out */, alarm /* and enemies were at home */, held, held_until /* so many who can open a castle could not, and until when that counts */, shun_next, shun[SHUNS], shun_until[SHUNS], open[16] /* since when there is a way for foot into the base of each enemy, 0 while there is none */ /* places where an army could do nothing */;
    float home_x, home_y, gather_x, gather_y;                // where the next army waits: as far forward as nobody threatens it
    Seen seen[MOST_SEEN];
    House houses[MOST_HOUSES];
    Squad squads[SQUADS];
    Rolled roll[MOST_ROLL]; int rolled;                      // our battalions a second ago, for the log of losses
    int looked[MOST_SITES];                                  // the frame in which we last saw each flag of the map
    int barred[MOST_SITES];                                  // nobody goes there before this frame: it was in vain
    char cleared[MOST_SITES];                                // the lair that stood there is gone
};
static General s_generals[MOST_PLAYERS];
static void forget_generals() { for (int i = 0; i < sizeof(s_generals) / 4; ++i) ((int *)s_generals)[i] = 0; }
static General *mine() { return &s_generals[me()]; }

enum { N_SQUAD, N_STATE, N_SINCE, N_BORN };                  // Note of a unit: its squad (first, for centre_of in army.cpp), a UnitState and since when, the frame we first saw it
enum UnitState { U_FIT, U_HURT, U_JOINING, U_LEFT /* a fight that went badly for him */ };
static float fitness(const Unit *u) { return u->health * u->men / u->full; }

// ---- Sorts of battalions, by name
static int sort_named(const char *name) { for (int i = 0; i < SORTS_KNOWN; ++i) if (same_text(SORT_NAMES[i], name)) return i; return -1; }
static int joined_named(const char *name) { for (int i = 0; i < JOINED_KNOWN; ++i) if (same_text(JOINED[i].name, name)) return i; return -1; }
static int gold_of(const Unit *u) {                          // what it is worth now: its price, less the dead and the wounds. What nobody buys, such as the Eye, is worth nothing
    int s = sort_named(u->name), j = s < 0 ? joined_named(u->name) : -1;
    float price = s >= 0 ? match_table.cost[s] : j >= 0 ? (float)(match_table.cost[JOINED[j].a] + match_table.cost[JOINED[j].b]) : u->kind & HERO ? (float)list_price(u) : u->hp / 4;
    return whole(price * (u->kind & HERO ? u->health : fitness(u)));
}
static int breed_of(const Faction *f, const char *name) { for (int i = 0; i < f->breed_count; ++i) if (same_text(f->breeds[i].name, name)) return i; return -1; }
static int breeds_in(const Faction *f, const Unit *u, int *a, int *b) {   // which of our breeds a battalion is made of: 0, 1 or 2 of them
    int j;
    *b = -1; *a = breed_of(f, u->name);
    if (*a >= 0) return 1;
    if ((j = joined_named(u->name)) < 0) return 0;
    *a = breed_of(f, SORT_NAMES[JOINED[j].a]); *b = breed_of(f, SORT_NAMES[JOINED[j].b]);
    return 2;
}
static int role_of(const Faction *f, const Unit *u) { int a, b, n = breeds_in(f, u, &a, &b); return n == 0 ? 0 : f->breeds[a].role | (n == 2 ? f->breeds[b].role : 0); }
static int gate_door(const Unit *b) { return named(b, "GateDoor") || named(b, "CastleDoor"); }
static int fights(const Unit *u) { return u->kind & TROOPS && u->kind & (BATTALION | MONSTER | INFANTRY) && !(u->kind & (SUMMONED | HERO | SIEGE)) && !u->inside; }
static int follows(const Unit *u, int squad) { return note(u)->v[N_SQUAD] == squad && note(u)->v[N_STATE] == U_FIT && fights(u); }   // it takes that squad's orders

// brain.h: what a battle behaviour may see and do. How to write one: README.md in this directory.
//
// A behaviour is a function called once a second for every Hard AI player. It sees only what that player sees now, and
// gives orders to battalions through the engine's own AI commands. Everybody's machine runs the same calls in the same
// order, so a behaviour must be a pure function of this API: no clock, no files, no static variables of its own (use
// note() and player_note()), no float printed or compared against anything from the screen.
//
// No C library behind this code: no new, no standard headers, no float to int casts except whole(), no function whose
// local variables take more than 4000 bytes.
#pragma once

// ---- Units ------------------------------------------------------------------------------------------------------------
// A unit is a battalion with its soldiers, or a single hero, monster, machine, building or flag.
enum Side { OWN = 1, ALLY = 2, ENEMY = 4, NEUTRAL = 8, FRIEND = OWN | ALLY, ANYONE = 15 };
enum Kind {                                                 // every unit is one of these ...
    INFANTRY = 1, CAVALRY = 2, HERO = 4, MONSTER = 8, SIEGE = 16, WORKER = 32, BUILDING = 64,
    FLAG = 128,                                             // an unbuilt base, outpost or plot: whoever stands there can take it
    // ... and may be some of these as well
    BATTALION = 256, ARCHER = 512, PIKE = 1024, TROLL = 2048, FLYER = 4096, SUMMONED = 8192, HEALER = 16384 /* a Well */,
    PLOT = 32768,                                           // a building plot of a base or a claimed settlement with nothing on it
    TROOPS = INFANTRY | CAVALRY | MONSTER, ARMY = TROOPS | HERO | SIEGE
};
enum Order { IDLE = 0, MOVING, ATTACKING, ATTACK_MOVING, GUARDING, USING_ABILITY, OTHER_ORDER };

struct Unit {
    int id;                 // the same for the unit's whole life, also through a formation change
    int side, kind;         // one Side bit; Kind bits
    int player;             // owner's index
    const char *name;       // the object's name in the ini files, such as "GondorArcherHorde"
    float x, y;             // centre of its living soldiers
    int men, full;          // soldiers alive, and how many a complete battalion of its sort has (1 and 1 for a single unit)
    float health;           // 0 to 1, of the soldiers alive
    float hp;               // hit points of all its soldiers together
    int level;              // experience level, from 1
    float speed;            // the most one soldier can walk in a second, with what slows or hastens him now
    float range;            // the longest weapon range of a soldier or a tower; not above 0 without a weapon
    int formation;          // 0 its first formation, 1 the other one, -1 it has only one
    int order;              // an Order
    int target;             // id of what most of its soldiers attack, or 0
    int fighting;           // how many of its soldiers have a target
    const char *team;       // the script team it is in ("" for units of others); the name in the mod's scripts
    int claimed;            // 0, or 1 + the number of the behaviour that has claimed it
    int inside;             // id of the building, tower or transport it is in, or 0
    unsigned char *object;  // this and the rest: for brain.cpp only
    int first_man, shown;
};

// All living units the player can see: for (Unit *u = 0; (u = next(u, ENEMY, HERO | MONSTER)) != 0;)
// Pointers are good for this call only. Keep ids, and turn them back with unit(id): 0 when dead or out of sight.
Unit *next(Unit *after, int sides, int kinds);
Unit *unit(int id);

int me();                                                   // index of the player this call is for
enum { MOST_PLAYERS = 16 };
const char *faction(int player);                            // "Gondor", "Isengard" ...; "" for an observer, the creeps or nobody. Ask random_is_shown() before using another player's
int random_is_shown();                                      // does the loading screen name the faction a player got who chose a random one?
int human_ally();                                           // is a human (no observer) on this player's side?
int frame();                                                // logic frame; 5 are one second
float distance(const Unit *a, const Unit *b);
float distance(const Unit *a, float x, float y);
Unit *nearest(float x, float y, float radius, int sides, int kinds);
int men_near(float x, float y, float radius, int sides, int kinds);     // soldiers; a single unit counts as one
int named(const Unit *u, const char *part);                 // does the unit's name contain this text?
int has_upgrade(const Unit *u, const char *upgrade);        // "Upgrade_GondorFireArrows"
int other_weapon(const Unit *u);                            // has the button been pressed that changes a single unit's weapon (stones for fists)?
int can_hit(const Unit *u, const Unit *enemy);              // some soldier can shoot or strike it from where he stands
float damage(const Unit *u, const Unit *enemy);             // one soldier's hit on one of theirs, by the ini's weapon and armour tables
float damage(const Unit *u, const Unit *enemy, const char *weapon);   // the same with a weapon named in weapon.ini, such as an ability's
float trample(const Unit *u, const Unit *enemy);            // what one rider or Mumak of u does to a man he rides over at speed, bonuses included
float spikes(const Unit *u, const Unit *rider);             // and what one man of u does to the rider who does that to him

// ---- Ground ------------------------------------------------------------------------------------------------------------
int base_of(int player, float *x, float *y);                // its citadel; 0 when that is gone. Start places are no secret in this game
const char *site(int i, float *x, float *y);                // the i-th flag, castle foundation or lair of the map as it was when this was first asked in the match, by its ini name; 0 after the last
int marker(const char *name, float *x, float *y);           // where an invisible object stands that the player's own scripts have put there, by its ini name
int visible(float x, float y);                              // does the player see this spot now?
int reachable(const Unit *u, float x, float y);             // is there a way for this unit to walk there?

int orders_left();                                          // of this minute's. Whoever only wants a better target leaves the last ten to those who run for their lives

// ---- Orders -----------------------------------------------------------------------------------------------------------
// They return 1 when the unit is doing it, 0 when the order was refused: another behaviour has claimed the unit, or the
// player's orders for this minute are used up. The same order again is free and does not restart the unit, so a
// behaviour simply says every second what it wants.
int move(Unit *u, float x, float y);                        // walks, does not stop to fight
int hold(Unit *u, float x, float y);                        // walks there and stands without taking up a target, until another order or the end of the claim
int attack_move(Unit *u, float x, float y);                 // walks and fights whatever comes near
int attack(Unit *u, Unit *enemy);
int guard(Unit *u, float x, float y);                       // stays about here and fights what comes near
int stop(Unit *u);
int face(Unit *u, float x, float y);
int enter(Unit *u, Unit *building);                         // 0 when it cannot go in there, or the place is full
int leave(Unit *u);                                         // out of the building, tower or transport it is in
int set_formation(Unit *u, int formation);                  // 0 or 1, see Unit::formation
int combine(Unit *u, Unit *other);                          // walks to the other and joins it; 0 when the two do not fit together

// Abilities by the name of their button in commandbutton.ini, "Command_SpecialAbilityGandalfWizardBlast".
enum Ability { NO_SUCH_ABILITY = 0, LOCKED, RECHARGING, READY };
int ability(const Unit *u, const char *button);
int use(Unit *u, const char *button);
int use_on(Unit *u, const char *button, Unit *target);
int use_at(Unit *u, const char *button, float x, float y);

// ---- Buying -----------------------------------------------------------------------------------------------------------
// The player's own buttons, by the check that greys out a human's, at the price and speed a human gets. Names are those
// of the ini files: a building on a PLOT, a battalion or hero (also a fallen one) in a building, an upgrade in a building
// or for a battalion, and on a FLAG of ours what turns it into plots ("Command_UnpackEconomyPlot" or a farm's name).
enum Sale { NOT_NOW = 0 /* locked, unfinished, or the queue is full */, FOR_SALE = 1, NOT_SOLD_HERE = 3, NOT_YET = 4 /* a flag still being taken, a hero on his way */, NO_MONEY = 5, NO_COMMAND_POINTS = 6, HAVE_IT = 7 };
int money();
int command_points();                                       // in use; a battalion counts from the moment it leaves the building
int command_point_limit();
const char *offer(const Unit *seller, int i);               // names of all its buttons sell, from i = 0; 0 after the last
int sale(const Unit *seller, const char *what);             // a Sale
int price(const Unit *seller, const char *what);            // 0 when it is not sold here
int list_price(const Unit *u);                              // of any unit, also an enemy's: every player can look that up
int buy(Unit *seller, const char *what);                    // 1 when it was ordered. Unlike a move, the same call again buys another one
int sell(Unit *building);
int rally(Unit *building, float x, float y);                // where its new battalions go; 0 when it trains none or there is no way
int finished(const Unit *building);                         // neither under construction nor being sold
const char *making(const Unit *building, int i);            // its queue, from i = 0, what it works on now; 0 after the last
int rebuild_keep();                                         // a Sale; FOR_SALE when it was ordered
int press(Unit *building, const char *button);              // a button that acts at once, for money: "Command_StartCitadelSelfRepair"
int set_gate(Unit *gate, int open);                         // 1 when it moves
float progress(const Unit *building);                       // 0 to 1, of what it works on now

// Powers. A science is bought ("SCIENCE_Heal"), the power it gives is cast ("SpellBookHeal", an Ability tells whether it can be).
int power_points();
int learn(const char *science);                             // 1 when the player has it now; 0 when the points do not suffice or something must be learnt before
int power(const char *name);
int cast(const char *name, float x, float y, int in_fog = 0);               // 0 when it is not ready, or a human could not place it there or does not see the spot

// ---- Living with the scripts ----------------------------------------------------------------------------------------
// The scripts order whole teams every few seconds. Claim a unit and their orders to it are held back until you release
// it, or for `seconds` after the last claim. Claiming again every second is the normal way to keep it. A behaviour with
// a higher priority can take a unit from one with a lower priority, not the other way round (then claim() returns 0).
// When the claim ends the unit gets the last order the scripts gave it meanwhile, if there was one.
int claim(Unit *u, int seconds);
void release(Unit *u);
int counter(const char *name);                              // the player's own script counter; 0 when it does not exist yet
void set_counter(const char *name, int value);
int flag(const char *name);
void set_flag(const char *name, int value);

// ---- Owning a player ------------------------------------------------------------------------------------------------------
const char *test_setting(const char *variable);               // an environment variable, for the test runner; 0 when it is not set
int map_seed();                                             // a number that differs from match to match and is the same on every machine
int may_rule();                                             // unless the test runner forbids it (BFME_GENERALS)
int honest();                                               // has this player given back EA's bonuses for Hard? Nobody may be owned before
void rule();                                                // from now on none of his scripts runs and no script team is trained
int ruled();

// ---- Memory ---------------------------------------------------------------------------------------------------------------
// Zero at the start of a match, and after loading a saved game, which holds only the script counters. Each behaviour has its own, so names cannot collide.
struct Note { int v[4]; };
struct PlayerNote { int v[16]; };
Note *note(const Unit *u);                                  // for one of the player's own units, until it dies
PlayerNote *player_note();

// ---- Small things -----------------------------------------------------------------------------------------------------
float root(float v);
int whole(float v);                                         // rounded to the nearest
void say(const char *what, const Unit *u, int a, int b);    // a line in the log, when one is kept; see README.md
void why(const char *what, const char *because, int a, int b, int c, int d);   // one line for a big decision: what, why, and the numbers that were compared
void describe(const Unit *u);                               // everything known about a unit, to the log

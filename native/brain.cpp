// brain.cpp: the hook in the game's logic frame, and brain.h on top of the engine. Compiled into a copy of the game exe
// by build.py. Addresses and layouts are those of the Patch 2.22 exe, found through Open-BFME-1.
#include "brain.h"

struct FILE;
extern "C" int _fltused = 0;
#define c_fopen (*(FILE *(__cdecl **)(const char *, const char *))0x013593BC)
#define c_fprintf (*(int(__cdecl **)(FILE *, const char *, ...))0x013593C0)
#define c_fflush (*(int(__cdecl **)(FILE *))0x013593A8)
#define c_getenv (*(char *(__cdecl **)(const char *))0x013593FC)

typedef unsigned char *Ptr;
#define PTR(p, o) (*(Ptr *)((Ptr)(p) + (o)))
#define I(p, o) (*(int *)((Ptr)(p) + (o)))
#define F(p, o) (*(float *)((Ptr)(p) + (o)))
#define B(p, o) (*((Ptr)(p) + (o)))
#define G(va) (*(Ptr *)(va))
#define TheGameLogic G(0x012F0898)
#define ThePlayerList G(0x012ED748)
// MSVC 7.1 has no __thiscall keyword: ecx is the first __fastcall argument and edx a dummy second one
#define ENGINE(ret, args, rva) ((ret(__fastcall *) args)(0x00400000 + (rva)))
#define VIRTUAL(ret, args, object, slot) (*(ret(__fastcall **) args)(PTR(object, 0) + (slot)))

enum {
    THINK_EVERY = 5, ORDERS_PER_MINUTE = 150, ORDER_BURST = 25, MINUTE = 300,
    MAX_PLAYERS = 16, MAX_BEHAVIOURS = 32, MAX_UNITS = 3000, MAX_MEN = 12000, MAX_OWN = 1500, HASH = 1024
};
enum { FROM_SCRIPT = 1 };                                    // CommandSourceType: orders the engine itself does not second-guess
enum { AI_MOVE = 0, AI_ATTACK_OBJECT = 0x0B, AI_ATTACK_MOVE = 0x0F, AI_GUARD = 0x1E };   // AICommandParms::m_cmd
enum { PASSIVE = -3, AGGRESSIVE = 2 };                       // attitudes; EA's own retreat script uses the first (drop the target, look for none), AI troops normally have the second

struct Behaviour { const char *name; void (*think)(); int priority, on; };
struct ScriptOrder { int have, cmd, target; float x, y, z; };
// What the brain remembers of a unit it may order
struct Memory {
    int id, seen, next;
    int claim, until;                                        // 1 + behaviour, and the frame it ends
    int code, target, at; float x, y;                        // the last order given here
    int passive, attitude, man_attitude;
    ScriptOrder held;                                        // the last order a script gave while it was claimed
    Note notes[MAX_BEHAVIOURS];
};
static Unit s_units[MAX_UNITS];
static Ptr s_men[MAX_MEN];
static int s_next_man[MAX_MEN], s_unit_count, s_men_count, s_built;
static Memory s_memory[MAX_OWN];
static int s_bucket[HASH], s_memory_count, s_free;
static PlayerNote s_player_notes[MAX_BEHAVIOURS][MAX_PLAYERS];
static int s_tokens[MAX_PLAYERS], s_relation[MAX_PLAYERS][MAX_PLAYERS], s_orders[MAX_PLAYERS], s_refused[MAX_PLAYERS];
static int s_unit_at[4 * HASH];                              // object id -> 1 + index in s_units, this frame
static struct { int frame, player, behaviour, code, target; float x, y; } s_click;   // the last order that cost one
static Ptr s_player;
static int s_me, s_frame, s_behaviour, s_mine, s_started, s_on, s_players, s_enabled[MAX_BEHAVIOURS], s_wake[MAX_PLAYERS], s_scripts;
static FILE *s_log;
static unsigned s_cycles, s_cycles_most;

// ---- Tools -----------------------------------------------------------------------------------------------------------------
static void fatal(const char *why) {
    if (s_log) { c_fprintf(s_log, "{\"ev\":\"fatal\",\"why\":\"brain: %s\"}\n", why); c_fflush(s_log); }
    *(int *)0 = 0;
}
float root(float v) { __asm { fld v } __asm { fsqrt } __asm { fstp v } return v; }
int whole(float v) { int i; __asm { fld v } __asm { fistp i } return i; }
static unsigned cycles() { unsigned t; __asm { rdtsc } __asm { mov t, eax } return t; }
static int contains(const char *s, const char *part) {
    for (; *s; ++s) { int i = 0; while (part[i] && s[i] == part[i]) ++i; if (!part[i]) return 1; }
    return 0;
}
static int same_text(const char *a, const char *b) {         // ini names are not case sensitive
    for (;; ++a, ++b) {
        int x = *a, y = *b;
        if (x >= 'A' && x <= 'Z') x += 32;
        if (y >= 'A' && y <= 'Z') y += 32;
        if (x != y) return 0;
        if (x == 0) return 1;
    }
}
static const char *text(Ptr string) { return string ? (const char *)(string + 8) : ""; }     // AsciiString's buffer
struct Name {                                                // an AsciiString for one call
    Ptr buffer;
    Name(const char *s) : buffer(0) { ENGINE(void, (void *, void *, const char *), 0x00061BF0)(&buffer, 0, s); }
    ~Name() { ENGINE(void, (void *), 0x00887940)(&buffer); }
};
static Ptr find_object(int id) { return id ? ENGINE(Ptr, (void *, void *, int), 0x0009A510)(TheGameLogic, 0, id) : 0; }
static Ptr final_template(Ptr object) { Ptr t = PTR(object, 4); while (PTR(t, 4)) t = PTR(t, 4); return t; }
static int bit(Ptr bits, int n) { return I(bits, (n >> 5) * 4) >> (n & 31) & 1; }
static int dead(Ptr o) { return B(o, 0x344) & 1; }
static Ptr owner(Ptr o) { return PTR(o, 0x23C) ? ENGINE(Ptr, (void *), 0x001BE3F0)(o) : 0; }
static int index_of(Ptr player) { int i = I(player, 0x24); if (i < 0 || i >= MAX_PLAYERS) fatal("player index"); return i; }
static Ptr player_at(int i) { return PTR(ThePlayerList, 0x14 + i * 4); }
static Ptr ai_of(const Unit *u) { return PTR(u->object, 0x204); }
static Ptr horde_of(Ptr o) {                                 // the HordeContain interface of a battalion's object
    Ptr contain = PTR(o, 0x1FC);
    return contain ? VIRTUAL(Ptr, (void *), contain, 0x68)(contain) : 0;
}
static int hard_ai(Ptr player) {
    Ptr ai = PTR(player, 0x220);
    return ai && VIRTUAL(unsigned char, (void *), ai, 0x2C)(ai)      // AIPlayer::isSkirmishAI
        && ENGINE(int, (void *), 0x000C9480)(player) == 2            // getPlayerDifficulty: DIFFICULTY_HARD
        && ENGINE(unsigned char, (void *), 0x000C9D10)(player);      // isPlayerActive
}

// ---- Units -----------------------------------------------------------------------------------------------------------------
enum {                                                       // KindOf bits
    K_STRUCTURE = 7, K_INFANTRY, K_CAVALRY, K_MONSTER, K_MACHINE, K_DOZER = 14, K_HARVESTER = 16, K_TRANSPORT = 21, K_PROJECTILE = 25, K_CASTLE_KEEP = 28, K_GARRISONABLE = 78,
    K_HERO = 89, K_BASE_FOUNDATION = 103, K_SIEGE_TOWER = 92, K_HORDE = 108, K_GARRISON = 117, K_BASE_SITE = 119, K_ARCHER = 132, K_PORTER = 142,
    K_TROLL = 174, K_SUMMONED = 177
};
enum { S_DESTROYED = 0, S_AIRBORNE = 6, S_STEALTHED = 15, S_DETECTED = 17, S_USING_ABILITY = 24 };   // object status bits

static int kind_of(Ptr o, const char *name) {
    Ptr k = final_template(o) + 0xC8;
    int kind;
    if (bit(k, K_PROJECTILE)) return 0;
    if (bit(k, K_BASE_SITE)) return FLAG;
    if (bit(k, K_STRUCTURE)) return bit(k, K_BASE_FOUNDATION) ? 0 : contains(name, "Well") ? BUILDING | HEALER : BUILDING;
    if (bit(k, K_HERO)) kind = HERO;
    else if ((bit(k, K_DOZER) && !contains(name, "Peasant")) || bit(k, K_HARVESTER) || bit(k, K_PORTER)) kind = WORKER;   // Rohan's peasants can build, but they are its infantry
    else if (bit(k, K_MONSTER)) kind = MONSTER;
    else if (bit(k, K_MACHINE)) kind = SIEGE;
    else if (bit(k, K_CAVALRY)) kind = CAVALRY;
    else if (bit(k, K_INFANTRY)) kind = INFANTRY;
    else return 0;
    if (bit(k, K_ARCHER)) kind |= ARCHER;
    if (bit(k, K_TROLL)) kind |= TROLL;
    if (bit(k, K_SUMMONED) || contains(name, "_Summoned")) kind |= SUMMONED;
    if (bit(o + 0x90, S_AIRBORNE)) kind |= FLYER;
    // the ini files have no kind for spears against horses
    if (contains(name, "Pike") || contains(name, "TowerShieldGuard") || contains(name, "HaradrimLancer") || contains(name, "Easterling")) kind |= PIKE;
    return kind;
}
static Unit *lookup(int id) {
    for (unsigned h = (unsigned)id % (4 * HASH); s_unit_at[h]; h = (h + 1) % (4 * HASH))
        if (s_units[s_unit_at[h] - 1].id == id) return &s_units[s_unit_at[h] - 1];
    return 0;
}
static Unit *unit_for(Ptr o, Ptr player) {
    int id = I(o, 0x74);
    Unit *u = lookup(id);
    if (u) return u;
    if (s_unit_count == MAX_UNITS) fatal("unit table full");
    u = &s_units[s_unit_count];
    for (int i = 0; i < sizeof(Unit) / 4; ++i) ((int *)u)[i] = 0;
    u->id = id; u->object = o; u->player = index_of(player);
    u->name = text(PTR(PTR(o, 4), 0x20)); u->kind = kind_of(o, u->name);
    u->team = ""; u->formation = -1; u->range = -1; u->level = 1; u->first_man = -1;
    unsigned h = (unsigned)id % (4 * HASH);
    while (s_unit_at[h]) h = (h + 1) % (4 * HASH);
    s_unit_at[h] = ++s_unit_count;
    return u;
}
static void add_man(Unit *u, Ptr o) {
    if (s_men_count == MAX_MEN) fatal("soldier table full");
    s_men[s_men_count] = o; s_next_man[s_men_count] = u->first_man; u->first_man = s_men_count++;
    ++u->men;
    u->x += F(o, 0x38); u->y += F(o, 0x3C);
    Ptr body = PTR(o, 0x200), ai = PTR(o, 0x204), xp = PTR(o, 0x210);
    if (body) { u->hp += F(body, 8); u->health += F(body, 0x10) > 0 ? F(body, 8) / F(body, 0x10) : 1.0f; }
    if (xp && I(xp, 0x28) > u->level) u->level = I(xp, 0x28);
    Ptr victim = ai ? find_object(I(ai, 0x40)) : 0;          // AIUpdateInterface::m_currentVictimID
    if (victim) {
        Ptr holder = PTR(victim, 0x214);
        int id = I(holder && bit(final_template(holder) + 0xC8, K_HORDE) ? holder : victim, 0x74);
        ++u->fighting;                                       // majority vote for the unit's target; `shown` counts the lead
        if (u->shown == 0) { u->target = id; u->shown = 1; } else if (u->target == id) ++u->shown; else --u->shown;
    }
}
static int order_of(const Unit *u) {
    Ptr ai = ai_of(u);
    if (ai == 0) return IDLE;
    if (bit(u->object + 0x90, S_USING_ABILITY)) return USING_ABILITY;
    switch (ENGINE(int, (void *), 0x0026F8F0)(ai)) {         // AIUpdateInterface::getAIStateType
    case 0: case 0xF423F: return u->fighting ? ATTACKING : IDLE;
    case 1: case 6: case 7: case 27: case 54: case 61: case 63: return MOVING;
    case 9: case 10: case 11: case 12: case 23: case 31: case 50: case 51: return ATTACKING;
    case 33: case 34: case 35: return ATTACK_MOVING;
    case 16: case 62: return GUARDING;
    case 42: return USING_ABILITY;                           // getting ready for it; the status bit only comes when it goes off
    case 1001: return u->fighting ? ATTACKING : MOVING;       // in flight: a dive, or just on the way
    }
    return OTHER_ORDER;
}
// Everything alive, once per frame; what a player sees of it is worked out when his turn comes
static void take_stock() {
    int i;
    if (s_built == s_frame) return;
    s_built = s_frame; s_unit_count = s_men_count = 0;
    for (i = 0; i < 4 * HASH; ++i) s_unit_at[i] = 0;
    for (Ptr o = PTR(TheGameLogic, 0xA8); o; o = PTR(o, 0x88)) {
        Ptr player = owner(o);
        if (player == 0 || dead(o) || bit(o + 0x90, S_DESTROYED)) continue;
        Ptr k = final_template(o) + 0xC8, holder = PTR(o, 0x214);
        if (bit(k, K_HORDE)) { unit_for(o, player)->kind |= BATTALION; continue; }
        if (holder && bit(final_template(holder) + 0xC8, K_HORDE)) {
            add_man(unit_for(holder, player), o);
        } else if (kind_of(o, text(PTR(PTR(o, 4), 0x20)))) add_man(unit_for(o, player), o);
    }
    for (i = 0; i < s_unit_count; ++i) {
        Unit *u = &s_units[i];
        u->shown = 0;
        if (u->men == 0) continue;                           // a battalion that is only just being made
        u->x /= u->men; u->y /= u->men; u->health /= u->men; u->full = u->men;
        Ptr man = s_men[u->first_man], ai = PTR(man, 0x204);
        if (u->kind & (BUILDING | FLAG)) continue;
        u->kind |= kind_of(man, text(PTR(PTR(man, 4), 0x20))) & (INFANTRY | CAVALRY | MONSTER | ARCHER | PIKE | TROLL | SUMMONED | FLYER);
        u->range = ENGINE(float, (void *), 0x001BE160)(man); // Object::getLargestWeaponRange
        if (ai) u->speed = 5 * ENGINE(float, (void *), 0x0026EC30)(ai);   // AIUpdateInterface::getCurLocomotorSpeed, per frame
        u->order = order_of(u);
        Ptr holder = PTR(u->object, 0x214);
        if (holder) u->inside = I(holder, 0x74);
        if (!(u->kind & BATTALION)) continue;
        Ptr horde = horde_of(u->object);
        if (horde == 0) fatal("battalion without a horde module");
        int slots = VIRTUAL(int, (void *), horde, 0x28)(horde);
        if (slots > u->full) u->full = slots;
        Ptr other = PTR(PTR(horde, -0xE0), 0x248);           // AlternateFormation of the formation it is in now
        // The object keeps its first name when it changes formation, and the other formation's "other" is the first one
        if (other && B(other, 8)) u->formation = same_text(text(other), u->name) ? 1 : 0;
    }
}
static int relation(Unit *a, Unit *b) {                      // of a's player to b's: 0 enemies, 1 neutral, 2 allies
    int *r = &s_relation[a->player][b->player];
    if (*r < 0) *r = ENGINE(int, (void *, void *, void *), 0x000F0E00)(PTR(a->object, 0x23C), 0, PTR(b->object, 0x23C));   // Team::getRelationship
    return *r;
}
int visible(float x, float y) {
    float at[3] = {x, y, 0};
    return ENGINE(int, (void *, void *, int, const float *), 0x008F7430)(G(0x012ED5BC), 0, s_me, at) == 0;   // ShroudManager::getShroudStatusForPlayer
}
static void look_around() {
    int i;
    Unit *mine = 0;
    for (i = 0; i < s_unit_count && mine == 0; ++i) if (s_units[i].player == s_me) mine = &s_units[i];
    for (i = 0; i < s_unit_count; ++i) {
        Unit *u = &s_units[i];
        u->shown = 0; u->side = 0; u->claimed = 0; u->team = "";
        if (u->men == 0 || mine == 0) continue;
        if (u->player == s_me) {
            Ptr team = PTR(PTR(u->object, 0x23C), 4);        // Team::m_proto
            if (team && (u->kind & (ARMY | WORKER))) u->team = text(PTR(team, 0x14));
            u->side = OWN; u->shown = 1;
            continue;
        }
        int r = relation(mine, u);
        u->side = r == 0 ? ENEMY : r == 2 ? ALLY : NEUTRAL;
        Ptr status = s_men[u->first_man] + 0x90;
        u->shown = u->side == ALLY || (visible(u->x, u->y) && !(bit(status, S_STEALTHED) && !bit(status, S_DETECTED)));
    }
}
Unit *next(Unit *after, int sides, int kinds) {
    for (Unit *u = after ? after + 1 : s_units; u < s_units + s_unit_count; ++u) if (u->shown && (u->side & sides) && (u->kind & kinds)) return u;
    return 0;
}
Unit *unit(int id) { Unit *u = id ? lookup(id) : 0; return u && u->shown ? u : 0; }
int me() { return s_me; }
int frame() { return s_frame; }
float distance(const Unit *a, float x, float y) { return root((a->x - x) * (a->x - x) + (a->y - y) * (a->y - y)); }
float distance(const Unit *a, const Unit *b) { return distance(a, b->x, b->y); }
Unit *nearest(float x, float y, float radius, int sides, int kinds) {
    Unit *best = 0;
    for (Unit *u = 0; (u = next(u, sides, kinds)) != 0;) { float d = distance(u, x, y); if (d <= radius) { best = u; radius = d; } }
    return best;
}
int men_near(float x, float y, float radius, int sides, int kinds) {
    int n = 0;
    for (Unit *u = 0; (u = next(u, sides, kinds)) != 0;) if (distance(u, x, y) <= radius) n += u->men;
    return n;
}
int named(const Unit *u, const char *part) { return contains(u->name, part); }
int has_upgrade(const Unit *u, const char *upgrade) {
    Name name(upgrade);
    Ptr t = ENGINE(Ptr, (void *, void *, void *), 0x0010B0E0)(G(0x012EF188), 0, &name);   // UpgradeCenter::findUpgrade
    if (t == 0) fatal(upgrade);
    // some upgrades sit on the battalion, some on its soldiers
    return ENGINE(unsigned char, (void *, void *, void *), 0x001C9F50)(u->object, 0, t) || ENGINE(unsigned char, (void *, void *, void *), 0x001C9F50)(s_men[u->first_man], 0, t);
}
static Ptr man_nearest(const Unit *u, float x, float y) {
    Ptr best = 0;
    float least = 0;
    for (int m = u->first_man; m >= 0; m = s_next_man[m]) {
        float dx = F(s_men[m], 0x38) - x, dy = F(s_men[m], 0x3C) - y, d = dx * dx + dy * dy;
        if (best == 0 || d < least) { best = s_men[m]; least = d; }
    }
    return best;
}
int can_hit(const Unit *u, const Unit *enemy) {
    Ptr man = man_nearest(u, enemy->x, enemy->y), victim = man_nearest(enemy, F(man, 0x38), F(man, 0x3C));
    return ENGINE(int, (void *, void *, int, void *, int), 0x001C77B0)(man, 0, 0, victim, FROM_SCRIPT) == 3;   // getAbleToAttackSpecificObject: ATTACKRESULT_POSSIBLE
}
// A weapon is a list of "nuggets". Arrows are a projectile nugget that names the weapon which goes off when it lands.
static float weapon_damage(Ptr weapon, Ptr templ, Ptr victim, int depth) {
    int carrier[16], input[64], i;                           // the carrier stands in for the warhead's own Weapon object
    float total = 0;
    for (i = 0; i < 16; ++i) carrier[i] = I(weapon, i * 4);
    carrier[1] = (int)templ;
    Ptr head = PTR(templ, 0x538);
    for (Ptr node = PTR(head, 0); node != head; node = PTR(node, 0)) {
        Ptr nugget = PTR(node, 8);
        // slot 2: do its RequiredUpgradeNames, ForbiddenUpgradeNames and target filter allow it?
        if (!VIRTUAL(unsigned char, (void *, void *, void *, void *), nugget, 8)(nugget, 0, carrier, victim)) continue;
        if (PTR(nugget, 0) == (Ptr)0x010CE9CC) {             // DamageNugget
            for (i = 0; i < 64; ++i) input[i] = 0;
            if (ENGINE(unsigned char, (void *, void *, void *, void *, void *), 0x002DB880)(nugget, 0, carrier, victim, input))   // generateDamageInfo
                total += ENGINE(float, (void *, void *, void *), 0x001C7C20)(victim, 0, input + 1);   // Object::estimateDamage, which applies the armour
        } else if (PTR(nugget, 0) == (Ptr)0x010CF104 && depth == 0) {   // ProjectileNugget
            Ptr warhead = PTR(nugget, 0x58);
            if (warhead) total += weapon_damage(weapon, warhead, victim, 1);
        }
    }
    return total;
}
float damage(const Unit *u, const Unit *enemy) {
    Ptr man = s_men[u->first_man], weapon = ENGINE(Ptr, (void *, void *, int *), 0x001BE230)(man, 0, 0);   // getCurrentWeapon
    return weapon && PTR(weapon, 4) ? weapon_damage(weapon, PTR(weapon, 4), s_men[enemy->first_man], 0) : 0;
}
float damage(const Unit *u, const Unit *enemy, const char *weapon) {
    Ptr string = 0, own = ENGINE(Ptr, (void *, void *, int *), 0x001BE230)(s_men[u->first_man], 0, 0);   // tells the engine who strikes
    ENGINE(void, (void *, void *, const char *), 0x00061BF0)(&string, 0, weapon);   // passed by value: the callee frees it
    Ptr templ = ENGINE(Ptr, (void *, void *, Ptr), 0x001E4F50)(G(0x012EF738), 0, string);   // WeaponStore::findWeaponTemplate
    if (templ == 0) fatal(weapon);
    return own ? weapon_damage(own, templ, s_men[enemy->first_man], 0) : 0;
}

// Riding over: the rider's CrushWeapon goes off on the soldier and the soldier's CrushRevengeWeapon on the rider, both with
// all bonuses. A combined battalion has two sorts of men, so this is the mean over them.
static float crush_damage(const Unit *u, const Unit *enemy, int which, const Unit *mean_of) {
    Ptr sort = 0;
    float total = 0, one = 0;
    for (int m = mean_of->first_man; m >= 0; m = s_next_man[m]) {
        if (PTR(s_men[m], 4) != sort) {
            Ptr weapon = PTR(mean_of == u ? s_men[m] : s_men[u->first_man], which);
            one = weapon && PTR(weapon, 4) ? weapon_damage(weapon, PTR(weapon, 4), mean_of == u ? s_men[enemy->first_man] : s_men[m], 0) : 0;
            sort = PTR(s_men[m], 4);
        }
        total += one;
    }
    return total / mean_of->men;
}
float trample(const Unit *u, const Unit *enemy) { return crush_damage(u, enemy, 0x2B8, enemy); }
float spikes(const Unit *u, const Unit *rider) { return crush_damage(u, rider, 0x2BC, u); }

// ---- Ground ----------------------------------------------------------------------------------------------------------------
int base_of(int player, float *x, float *y) {
    Unit *base = 0;                                          // a castle, or the camp of a map without castles; a camp beside a castle is an outpost
    for (int i = 0; i < s_unit_count; ++i) {
        Unit *u = &s_units[i];
        if (u->player != player || !(u->kind & BUILDING) || !bit(final_template(u->object) + 0xC8, K_CASTLE_KEEP)) continue;
        if (contains(u->name, "CastleBaseKeep")) { base = u; break; }
        if (contains(u->name, "CampKeep")) base = u;         // farms and outposts are "keeps" too
    }
    if (base == 0) return 0;
    *x = base->x; *y = base->y;
    return 1;
}
int marker(const char *name, float *x, float *y) {
    for (Ptr o = PTR(TheGameLogic, 0xA8); o; o = PTR(o, 0x88)) {
        if (owner(o) != s_player || bit(o + 0x90, S_DESTROYED) || !same_text(text(PTR(PTR(o, 4), 0x20)), name)) continue;
        *x = F(o, 0x38); *y = F(o, 0x3C);
        return 1;
    }
    return 0;
}
int reachable(const Unit *u, float x, float y) {
    float at[3] = {x, y, F(u->object, 0x40)};
    Ptr ai = ai_of(u);
    return ai && ENGINE(unsigned char, (void *, void *, const float *), 0x0026F240)(ai, 0, at);   // isQuickPathAvailable
}

// ---- Memory ----------------------------------------------------------------------------------------------------------------
static Memory *recall(int id) {
    for (int m = s_bucket[(unsigned)id % HASH]; m; m = s_memory[m - 1].next) if (s_memory[m - 1].id == id) return &s_memory[m - 1];
    return 0;
}
static Memory *remember(int id) {
    Memory *m = recall(id);
    if (m) return m;
    if (s_free) { m = &s_memory[s_free - 1]; s_free = m->next; }
    else if (s_memory_count < MAX_OWN) m = &s_memory[s_memory_count++];
    else fatal("memory full");
    for (int i = 0; i < sizeof(Memory) / 4; ++i) ((int *)m)[i] = 0;
    m->id = id; m->next = s_bucket[(unsigned)id % HASH]; s_bucket[(unsigned)id % HASH] = m - s_memory + 1;
    m->code = -1;
    return m;
}
static void forget_the_dead() {
    for (int b = 0; b < HASH; ++b)
        for (int *link = &s_bucket[b]; *link;) {
            Memory *m = &s_memory[*link - 1];
            if (lookup(m->id)) { link = &m->next; continue; }
            int slot = *link;
            *link = m->next; m->next = s_free; m->id = 0; s_free = slot;
        }
}
Note *note(const Unit *u) { return &remember(u->id)->notes[s_behaviour]; }
PlayerNote *player_note() { return &s_player_notes[s_behaviour][s_me]; }

// ---- Orders -----------------------------------------------------------------------------------------------------------------
enum Code { O_MOVE, O_HOLD, O_ATTACK_MOVE, O_ATTACK, O_GUARD, O_STOP, O_FACE, O_ENTER, O_LEAVE, O_FORMATION, O_COMBINE, O_USE, CODES };
static const char *CODE_NAMES[CODES] = {"move", "hold", "attack_move", "attack", "guard", "stop", "face", "enter", "leave", "formation", "combine", "use"};
static const char *behaviour_name();
static int priority_of(int behaviour);

void say(const char *what, const Unit *u, int a, int b) {
    if (s_log == 0) return;
    c_fflush(0);                                             // the test runner writes to the same file
    c_fprintf(s_log, "{\"ev\":\"brain\",\"f\":%d,\"player\":%d,\"by\":\"%s\",\"do\":\"%s\",\"unit\":%d,\"name\":\"%s\",\"men\":%d,\"at\":[%.0f,%.0f],\"a\":%d,\"b\":%d}\n", s_frame, s_me,
              behaviour_name(), what, u ? u->id : 0, u ? u->name : "", u ? u->men : 0, u ? (double)u->x : 0.0, u ? (double)u->y : 0.0, a, b);
    c_fflush(s_log);
}
void describe(const Unit *u) {
    if (s_log == 0) return;
    c_fflush(0);                                             // the test runner writes to the same file
    c_fprintf(s_log, "{\"ev\":\"unit\",\"f\":%d,\"seen_by\":%d,\"id\":%d,\"player\":%d,\"side\":%d,\"kind\":%d,\"name\":\"%s\",\"at\":[%.0f,%.0f],\"men\":%d,\"full\":%d,\"health\":%.2f,\"hp\":%.0f,\"level\":%d,"
              "\"speed\":%.0f,\"range\":%.0f,\"formation\":%d,", s_frame, s_me, u->id, u->player, u->side, u->kind, u->name, (double)u->x, (double)u->y, u->men, u->full, (double)u->health, (double)u->hp,
              u->level, (double)u->speed, (double)u->range, u->formation);
    c_fprintf(s_log, "\"order\":%d,\"state\":%d,\"target\":%d,\"fighting\":%d,\"team\":\"%s\",\"claimed\":%d,\"inside\":%d,\"attitude\":%d}\n", u->order, ai_of(u) ? ENGINE(int, (void *), 0x0026F8F0)(ai_of(u)) : -1,
              u->target, u->fighting, u->team, u->claimed, u->inside, ai_of(u) ? I(ai_of(u), 0x1F8) : 0);
    c_fflush(s_log);
}
static void set_attitude(Ptr object, int from, int to) {     // a script may have set its own meanwhile; only ours is undone
    Ptr ai = PTR(object, 0x204);
    if (ai && (from == 0 || I(ai, 0x1F8) == from)) ENGINE(void, (void *, void *, int), 0x0027DEF0)(ai, 0, to);
}
// An aggressive unit takes up a new target right after any order to walk, so for a walk it is made passive
static void walk_quietly(Unit *u, Memory *m, int on) {
    if (on == m->passive) return;
    if (on) { m->attitude = I(ai_of(u), 0x1F8); m->man_attitude = PTR(s_men[u->first_man], 0x204) ? I(PTR(s_men[u->first_man], 0x204), 0x1F8) : m->attitude; }
    if (on && m->attitude == PASSIVE) return;                // a script has already done it
    m->passive = on;
    set_attitude(u->object, on ? 0 : PASSIVE, on ? PASSIVE : m->attitude);
    if (u->kind & BATTALION) for (int i = u->first_man; i >= 0; i = s_next_man[i]) set_attitude(s_men[i], on ? 0 : PASSIVE, on ? PASSIVE : m->man_attitude);
}
enum { REFUSED = 0, UNDERWAY = 1, GO = 2 };
static int may(Unit *u, int code, float x, float y, int target) {
    if (u->side != OWN) fatal("order to a unit of another player");
    if (ai_of(u) == 0) return REFUSED;
    Memory *m = remember(u->id);
    if (m->claim && m->claim != s_behaviour + 1) return REFUSED;
    if (m->code == code && m->target == target && (m->x - x) * (m->x - x) + (m->y - y) * (m->y - y) < 40.0f * 40.0f) {
        int age = s_frame - m->at, busy = 0;
        switch (code) {
        case O_MOVE: case O_HOLD: busy = u->order == MOVING || distance(u, x, y) < 60.0f; break;
        case O_ATTACK_MOVE: busy = u->order == ATTACK_MOVING || u->fighting || distance(u, x, y) < 60.0f; break;
        case O_ATTACK: busy = u->target == target || (u->order == ATTACKING && age < 50); break;
        case O_GUARD: busy = u->order == GUARDING || u->fighting; break;
        case O_STOP: busy = u->order == IDLE; break;
        case O_ENTER: busy = u->inside == target || age < 50; break;
        case O_LEAVE: busy = u->inside == 0; break;
        case O_COMBINE: busy = age < 50; break;
        }
        if (busy || age < 15) return UNDERWAY;
    }
    // The same order to several units in the same moment is one click with all of them selected
    int together = s_click.frame == s_frame && s_click.player == s_me && s_click.behaviour == s_behaviour && s_click.code == code && s_click.target == target
        && (s_click.x - x) * (s_click.x - x) + (s_click.y - y) * (s_click.y - y) < 200.0f * 200.0f;
    if (!together) {
        if (s_tokens[s_me] < MINUTE) { ++s_refused[s_me]; return REFUSED; }
        s_tokens[s_me] -= MINUTE; ++s_orders[s_me];
        s_click.frame = s_frame; s_click.player = s_me; s_click.behaviour = s_behaviour; s_click.code = code; s_click.target = target; s_click.x = x; s_click.y = y;
    }
    m->code = code; m->target = target; m->x = x; m->y = y; m->at = s_frame;
    say(CODE_NAMES[code], u, target ? target : whole(x), target ? 0 : whole(y));
    walk_quietly(u, m, code == O_MOVE || code == O_HOLD);
    return GO;
}
// Every order goes to the battalion's own object: its soldiers take theirs from it (HordeContain::attackTargetNow)
struct Orders { Orders() { s_mine = 1; } ~Orders() { s_mine = 0; } };   // lets brain_command() tell our orders from a script's
static Ptr commands(const Unit *u) { return ai_of(u) + 0x20; }           // its AICommandInterface
static void position_order(const Unit *u, int rva, float x, float y) {   // for the commands that take (position, source)
    Orders ours;
    float at[3] = {x, y, F(u->object, 0x40)};
    ENGINE(void, (void *, void *, const float *, int), rva)(commands(u), 0, at, FROM_SCRIPT);
}
static void object_order(const Unit *u, int rva, Ptr target) {           // (object, source)
    Orders ours;
    ENGINE(void, (void *, void *, void *, int), rva)(commands(u), 0, target, FROM_SCRIPT);
}
static void position_order(const Unit *u, int rva, float x, float y, int extra) {   // (position, shots or guard mode, source)
    Orders ours;
    float at[3] = {x, y, F(u->object, 0x40)};
    ENGINE(void, (void *, void *, const float *, int, int), rva)(commands(u), 0, at, extra, FROM_SCRIPT);
}
enum { UNLIMITED = 0x7FFFFFFF };                             // shots
int move(Unit *u, float x, float y) { int r = may(u, O_MOVE, x, y, 0); if (r == GO) position_order(u, 0x000D86C0, x, y); return r != REFUSED; }
int hold(Unit *u, float x, float y) { int r = may(u, O_HOLD, x, y, 0); if (r == GO) position_order(u, 0x000D86C0, x, y); return r != REFUSED; }
int attack_move(Unit *u, float x, float y) { int r = may(u, O_ATTACK_MOVE, x, y, 0); if (r == GO) position_order(u, 0x00153AF0, x, y, UNLIMITED); return r != REFUSED; }
int guard(Unit *u, float x, float y) { int r = may(u, O_GUARD, x, y, 0); if (r == GO) position_order(u, 0x00154550, x, y, 0); return r != REFUSED; }
int face(Unit *u, float x, float y) { int r = may(u, O_FACE, x, y, 0); if (r == GO) position_order(u, 0x002A7F40, x, y); return r != REFUSED; }
int attack(Unit *u, Unit *enemy) {
    int r = may(u, O_ATTACK, 0, 0, enemy->id);
    if (r == GO) { Orders ours; ENGINE(void, (void *, void *, void *, int, int), 0x001535A0)(commands(u), 0, enemy->object, UNLIMITED, FROM_SCRIPT); }
    return r != REFUSED;
}
int stop(Unit *u) {
    int r = may(u, O_STOP, 0, 0, 0);
    if (r == GO) { Orders ours; ENGINE(void, (void *, void *, int), 0x000D87E0)(commands(u), 0, FROM_SCRIPT); }
    return r != REFUSED;
}
int enter(Unit *u, Unit *building) {
    // canEnterObject alone also says yes to parts of a castle; soldiers sent there vanish and the game can end
    Ptr k = final_template(building->object) + 0xC8;
    if ((!bit(k, K_GARRISON) && !bit(k, K_GARRISONABLE) && !bit(k, K_TRANSPORT) && !bit(k, K_SIEGE_TOWER)) || bit(k, K_CASTLE_KEEP)) return 0;
    unsigned char more = 0;                                  // ActionManager::canEnterObject(who, where, source, CHECK_CAPACITY, out)
    if (!ENGINE(unsigned char, (void *, void *, void *, void *, int, int, unsigned char *), 0x000C5440)(G(0x012ED700), 0, u->object, building->object, FROM_SCRIPT, 0, &more)) return 0;
    int r = may(u, O_ENTER, 0, 0, building->id);
    if (r == GO) object_order(u, 0x000D89C0, building->object);
    return r != REFUSED;
}
int leave(Unit *u) { int r = may(u, O_LEAVE, 0, 0, 0); if (r == GO) object_order(u, 0x00154330, 0); return r != REFUSED; }
int combine(Unit *u, Unit *other) {
    if (!ENGINE(unsigned char, (void *, void *, void *, void *, int), 0x000C4080)(G(0x012ED700), 0, u->object, other->object, FROM_SCRIPT)) return 0;   // ActionManager: may these two?
    int r = may(u, O_COMBINE, 0, 0, other->id);
    if (r == GO) object_order(u, 0x00152C20, other->object);
    return r != REFUSED;
}
int set_formation(Unit *u, int formation) {
    if (u->formation == formation) return 1;
    if (u->formation < 0) return 0;
    Ptr horde = horde_of(u->object);
    if (!VIRTUAL(unsigned char, (void *), horde, 0x58)(horde)) return 0;   // what the engine asks before it obeys the player's button
    // The button itself (HORDE_TOGGLE_FORMATION) must not be used: it sends a network command from this machine's player
    int r = may(u, O_FORMATION, (float)formation, 0, 0);
    if (r == GO) { VIRTUAL(void, (void *), horde, 0x5C)(horde); u->formation = formation; }
    return r != REFUSED;
}
// ---- Abilities
static Ptr button_named(const char *name) {
    Name n(name);
    Ptr b = ENGINE(Ptr, (void *, void *, void *), 0x004A0310)(G(0x012F33F8), 0, &n);   // ControlBar::findCommandButton
    if (b == 0) fatal(name);
    int type = I(b, 0x10);
    if (type == 35 || type == 37 || type == 50) fatal("this button sends a network command; use set_formation()");
    return b;
}
static int readiness(const Unit *u, Ptr button) {
    if (!ENGINE(unsigned char, (void *, void *, void *), 0x001C4A30)(u->object, 0, button)) return NO_SUCH_ABILITY;   // in its command set now?
    Ptr power = PTR(button, 0x34);
    if (power == 0) return READY;
    Ptr module = ENGINE(Ptr, (void *, void *, void *), 0x001BF410)(u->object, 0, power);   // getSpecialPowerModule
    if (VIRTUAL(unsigned char, (void *), module, 4)(module)) return READY;
    return I(module, 8) > 0 || B(module, 0x14) ? LOCKED : RECHARGING;   // paused until a level or an upgrade unlocks it
}
int ability(const Unit *u, const char *button) { return readiness(u, button_named(button)); }
static int may_use(Unit *u, Ptr button, float x, float y, int target) {
    if (readiness(u, button) != READY) return REFUSED;
    int r = may(u, O_USE, x, y, target ? target : (int)button);
    if (r == GO) say("button", u, 0, 0);
    return r;
}
int use(Unit *u, const char *button) {
    Ptr b = button_named(button);
    int r = may_use(u, b, 0, 0, 0);
    if (r == GO) { Orders ours; ENGINE(void, (void *, void *, void *, int, int), 0x001D1020)(u->object, 0, b, FROM_SCRIPT, 0); }
    return r != REFUSED;
}
int use_on(Unit *u, const char *button, Unit *target) {
    Ptr b = button_named(button), victim = man_nearest(target, u->x, u->y);
    if (!ENGINE(unsigned char, (void *, void *, void *, void *), 0x0049ACF0)(b, 0, u->object, victim)) return 0;   // friend, enemy or either?
    int r = may_use(u, b, 0, 0, target->id);
    if (r == GO) { Orders ours; ENGINE(void, (void *, void *, void *, void *, int, int), 0x001D1D10)(u->object, 0, b, victim, FROM_SCRIPT, 0); }
    return r != REFUSED;
}
int use_at(Unit *u, const char *button, float x, float y) {
    Ptr b = button_named(button);
    int r = may_use(u, b, x, y, 0);
    float at[3] = {x, y, F(u->object, 0x40)};
    if (r == GO) { Orders ours; ENGINE(void, (void *, void *, void *, const float *, int, int), 0x001D1FA0)(u->object, 0, b, at, FROM_SCRIPT, 0); }
    return r != REFUSED;
}

// ---- Scripts -----------------------------------------------------------------------------------------------------------------
static void end_claim(Unit *u, Memory *m) {
    ScriptOrder h = m->held;
    m->claim = 0; m->held.have = 0; m->code = -1; u->claimed = 0;
    walk_quietly(u, m, 0);
    Ptr target = find_object(h.target);
    if (h.have == 0 || (h.cmd != AI_MOVE && h.cmd != AI_ATTACK_MOVE && h.cmd != AI_GUARD && (h.cmd != AI_ATTACK_OBJECT || target == 0 || dead(target)))) return;
    say("back_to_script", u, h.cmd, h.target);
    switch (h.cmd) {
    case AI_MOVE: position_order(u, 0x000D86C0, h.x, h.y); break;
    case AI_ATTACK_MOVE: position_order(u, 0x00153AF0, h.x, h.y, UNLIMITED); break;
    case AI_GUARD: position_order(u, 0x00154550, h.x, h.y, 0); break;
    case AI_ATTACK_OBJECT: { Orders ours; ENGINE(void, (void *, void *, void *, int, int), 0x001535A0)(commands(u), 0, target, UNLIMITED, FROM_SCRIPT); }
    }
}
int claim(Unit *u, int seconds) {
    if (u->side != OWN) fatal("claim on a unit of another player");
    Memory *m = remember(u->id);
    if (m->claim && m->claim != s_behaviour + 1) {
        if (priority_of(m->claim - 1) >= priority_of(s_behaviour)) return 0;
        m->code = -1;
        walk_quietly(u, m, 0);
    }
    if (m->claim != s_behaviour + 1) say("claim", u, m->claim, seconds);
    u->claimed = m->claim = s_behaviour + 1; m->until = s_frame + seconds * 5;
    return 1;
}
void release(Unit *u) { Memory *m = recall(u->id); if (m && m->claim == s_behaviour + 1) { say("release", u, 0, 0); end_claim(u, m); } }

// Counters and flags belong to the player whose script sets them; "Player_1/name" is how the engine names another's
static Ptr scoped(const char *name) {
    char full[128];
    int n = 0, i;
    const char *player = text(PTR(s_player, 0x1C));
    for (i = 0; player[i]; ++i) full[n++] = player[i];
    full[n++] = '/';
    for (i = 0; name[i]; ++i) { if (n == 127) fatal("counter name too long"); full[n++] = name[i]; }
    full[n] = 0;
    Ptr string = 0;                                          // passed by value: the callee frees it
    ENGINE(void, (void *, void *, const char *), 0x00061BF0)(&string, 0, full);
    return string;
}
static int *counter_cell(const char *name) { return ENGINE(int *, (void *, void *, Ptr), 0x00344C50)(G(0x012F076C), 0, scoped(name)); }
static unsigned char *flag_cell(const char *name) { return ENGINE(unsigned char *, (void *, void *, Ptr), 0x00344F40)(G(0x012F076C), 0, scoped(name)); }
int counter(const char *name) { return *counter_cell(name); }
void set_counter(const char *name, int value) { *counter_cell(name) = value; }
int flag(const char *name) { return *flag_cell(name); }
void set_flag(const char *name, int value) { *flag_cell(name) = value != 0; }

// ---- The behaviours, and the frame -------------------------------------------------------------------------------------
#include "behaviours/list.h"
enum { BEHAVIOURS = sizeof(LIST) / sizeof(LIST[0]) };
typedef char TOO_MANY_BEHAVIOURS[BEHAVIOURS <= MAX_BEHAVIOURS ? 1 : -1];
static const char *behaviour_name() { return s_behaviour < 0 ? "brain" : LIST[s_behaviour].name; }
static int priority_of(int behaviour) { return LIST[behaviour].priority; }

// BFME_BRAIN unset: every behaviour that is on in the list. BFME_BRAIN=0: none, and the game is the one without this
// code. BFME_BRAIN=a,b: just these. BFME_BRAINPLAYERS=13: only for Player_1 and Player_3. BFME_LOG: a file for the log.
static int listed(const char *names, const char *name) {
    while (*names) {
        int i = 0;
        while (name[i] && names[i] == name[i]) ++i;
        if (name[i] == 0 && (names[i] == ',' || names[i] == 0)) return 1;
        while (*names && *names != ',') ++names;
        if (*names) ++names;
    }
    return 0;
}
static void configure() {
    const char *names = c_getenv("BFME_BRAIN"), *who = c_getenv("BFME_BRAINPLAYERS"), *log = c_getenv("BFME_LOG");
    int i, found = 0, wanted = 0;
    s_started = 1; s_on = 0; s_behaviour = -1;
    if (log && s_log == 0) s_log = c_fopen(log, "a");

    for (i = 0; i < BEHAVIOURS; ++i) {
        if (i && LIST[i].priority > LIST[i - 1].priority) fatal("behaviours/list.h must run from high to low priority");
        s_enabled[i] = names ? listed(names, LIST[i].name) : LIST[i].on;
        found += s_enabled[i]; s_on |= s_enabled[i];
    }
    if (names && names[0] == '0' && names[1] == 0) return;
    if (names) { wanted = 1; for (i = 0; names[i]; ++i) if (names[i] == ',') ++wanted; if (found != wanted) fatal("BFME_BRAIN names a behaviour that does not exist"); }
    s_players = -1;
    if (who) for (s_players = 0; *who; ++who) { if (*who < '1' || *who > '8') fatal("BFME_BRAINPLAYERS takes digits 1 to 8"); s_players |= 1 << (*who - '0'); }
}
static void reset(int now) {
    int i, j;
    configure();
    s_memory_count = s_free = 0; s_click.frame = -1; s_built = -1; s_cycles = s_cycles_most = 0;
    for (i = 0; i < HASH; ++i) s_bucket[i] = 0;
    for (i = 0; i < sizeof(s_player_notes) / 4; ++i) ((int *)s_player_notes)[i] = 0;
    for (i = 0; i < MAX_PLAYERS; ++i) { s_wake[i] = now > 1; s_tokens[i] = ORDER_BURST * MINUTE; s_orders[i] = s_refused[i] = 0; for (j = 0; j < MAX_PLAYERS; ++j) s_relation[i][j] = -1; }
}
static int chosen(Ptr player) {
    const char *n = text(PTR(player, 0x1C));
    if (s_players == -1) return 1;
    while (*n) ++n;
    return s_players >> (n[-1] - '0') & 1;                   // "Player_3"
}
static void think(Ptr player) {
    s_player = player; s_me = index_of(player);
    look_around();
    s_behaviour = -1;
    if (s_wake[s_me]) {                                      // after loading: nobody remembers whom the brain had made passive
        s_wake[s_me] = 0;
        for (int i = 0; i < s_unit_count; ++i) if (s_units[i].side == OWN && s_units[i].kind & ARMY) {
            set_attitude(s_units[i].object, PASSIVE, AGGRESSIVE);
            for (int k = s_units[i].first_man; k >= 0; k = s_next_man[k]) set_attitude(s_men[k], PASSIVE, AGGRESSIVE);
        }
    }
    for (Unit *u = 0; (u = next(u, OWN, ARMY)) != 0;) {
        Memory *m = recall(u->id);
        if (m == 0) continue;
        if (m->claim && m->until <= s_frame) end_claim(u, m);
        if (m->passive && m->code != O_HOLD && (m->code != O_MOVE || (u->order != MOVING && s_frame - m->at > 10))) walk_quietly(u, m, 0);
        // Scripts set the attitude of whole teams as well. That is no order, so the claim does not hold it back.
        if (m->claim && m->passive && I(ai_of(u), 0x1F8) != PASSIVE) { m->passive = 0; walk_quietly(u, m, 1); }
        u->claimed = m->claim;
    }
    for (int b = 0; b < BEHAVIOURS; ++b) if (s_enabled[b]) { s_behaviour = b; LIST[b].think(); }
    s_behaviour = -1;
}
static void report() {
    if (s_log == 0) return;
    c_fflush(0);                                             // the test runner writes to the same file
    c_fprintf(s_log, "{\"ev\":\"brain_cost\",\"f\":%d,\"units\":%d,\"men\":%d,\"remembered\":%d,\"kcycles_a_frame\":%u,\"most\":%u,\"orders\":[", s_frame, s_unit_count, s_men_count, s_memory_count, s_cycles / 250, s_cycles_most);
    for (int i = 0; i < MAX_PLAYERS; ++i) c_fprintf(s_log, "%s%d", i ? "," : "", s_orders[i]);
    c_fprintf(s_log, "],\"refused\":[");
    for (int j = 0; j < MAX_PLAYERS; ++j) c_fprintf(s_log, "%s%d", j ? "," : "", s_refused[j]);
    c_fprintf(s_log, "]}\n");
    c_fflush(s_log);
    s_cycles = s_cycles_most = 0;
}
// Entry of ScriptEngine::update: once per logic frame, before the scripts, on every machine and in replays
extern "C" __declspec(dllexport) void __cdecl brain_frame(void *) {
    if (TheGameLogic == 0 || ThePlayerList == 0) return;
    int mode = I(TheGameLogic, 0x10C), now = I(TheGameLogic, 0x3C);
    if (mode == 4 || mode == 8 || (s_started && now == s_frame)) return;   // the shell's map, no game, or a paused one
    if (!s_started || now != s_frame + 1) reset(now);           // a new match, or a loaded one: start afresh
    s_frame = now;
    if (!s_on) return;
    unsigned began = cycles();
    int count = I(ThePlayerList, 0x10);
    for (int i = 0; i < count; ++i) {
        Ptr player = player_at(i);
        int p = index_of(player);
        if (s_tokens[p] < ORDER_BURST * MINUTE) s_tokens[p] += ORDERS_PER_MINUTE;
        if ((now + p) % THINK_EVERY || now < 25 || !hard_ai(player) || !chosen(player)) continue;
        if (s_built != now) { take_stock(); forget_the_dead(); }
        think(player);
    }
    unsigned spent = (cycles() - began) >> 10;
    s_cycles += spent; if (spent > s_cycles_most) s_cycles_most = spent;
    if (now % 250 == 0) report();
}
// Around ScriptEngine::executeActions, through which every action of a map's or an AI's script goes; a subroutine calls it again from inside.
extern "C" __declspec(dllexport) void __cdecl script_begins() { ++s_scripts; }
extern "C" __declspec(dllexport) void __cdecl script_ends() { --s_scripts; }
// Entry of AIUpdateInterface::aiDoCommand: non-zero makes the engine drop the command. Only a script's order to a claimed unit is dropped.
// The source alone does not tell: the game's own rules also give orders as FROM_SCRIPT. A dying troll's last rage is one; the game has made him
// immortal for it just before, so without that order he never died. A burning Ent's run to the water is another.
extern "C" __declspec(dllexport) int __cdecl brain_command(void *command_interface, void *parms) {
    if (!s_on || s_mine || s_scripts == 0 || I(parms, 4) != FROM_SCRIPT || (unsigned)(I(TheGameLogic, 0x3C) - s_frame) > 1) return 0;
    Memory *m = recall(I(PTR(command_interface, 8 - 0x20), 0x74));   // the interface sits at +0x20 of the AI module, its object at +8
    if (m == 0 || m->claim == 0 || m->until <= s_frame) return 0;
    m->held.have = 1; m->held.cmd = I(parms, 0); m->held.x = F(parms, 8); m->held.y = F(parms, 0xC);
    m->held.target = PTR(parms, 0x14) ? I(PTR(parms, 0x14), 0x74) : 0;
    return 1;
}
// Ctrl+B and its delete key ask whether this is a network game (mode 1 or 5). In a skirmish (2) beacons work as well.
extern "C" __declspec(dllexport) int __fastcall beacons_allowed(void *logic) { int mode = I(logic, 0x10C); return mode == 1 || mode == 2 || mode == 5; }

// g++ -std=c++17 -ffunction-sections -Wl,--gc-sections bench/test_army.cpp -o build/test_army && build/test_army
#include <cassert>
#include <cmath>
#include <cstring>
#include "../native/brain.h"
static bool same_text(const char *a, const char *b) { return !std::strcmp(a, b); }
#include "../native/behaviours/wish.cpp"
#include "../native/behaviours/army.cpp"

// One battalion per side. Only next() supplies contact, never the cached order.
static Unit units[2];
static Note notes[2];
static PlayerNote player;
static int now = 1000, orders;
static float tx, ty;
int frame() { return now; }
int me() { return 4; }
Note *note(const Unit *u) { return notes + (u - units); }
PlayerNote *player_note() { return &player; }
int whole(float x) { return std::lround(x); }
float root(float x) { return std::sqrt(x); }
int named(const Unit *u, const char *s) { return std::strstr(u->name, s) != nullptr; }
float distance(const Unit *u, float x, float y) { return std::hypot(u->x-x, u->y-y); }
float distance(const Unit *u, const Unit *v) { return distance(u, v->x, v->y); }
Unit *next(Unit *u, int sides, int kinds) {
    for (u = u ? u+1 : units; u < units+2; ++u) if ((u->side & sides) && (u->kind & kinds)) return u;
    return nullptr;
}
Unit *nearest(float x, float y, float r, int sides, int kinds) {
    Unit *u = next(nullptr, sides, kinds);
    return u && distance(u,x,y) < r ? u : nullptr;
}
Unit *unit(int) { return nullptr; }
float damage(const Unit *, const Unit *) { return 1; }
int base_of(int, float *, float *) { return 0; }
int claim(Unit *, int) { return 1; }
int guard(Unit *, float, float) { return 1; }
int move(Unit *, float, float) { return 1; }
int attack(Unit *, Unit *) { assert(false); return 0; }
int attack_move(Unit *, float x, float y) { ++orders; tx=x; ty=y; return 1; }
void say(const char *, const Unit *, int, int) {}

static void tick(int wished = 1) {
    now += 5;
    orders = 0;
    lead(SECOND, 3200, 2400, .25f, 0, wished, 1);
}
int main() {
    for (Unit &u : units) {
        u.kind = INFANTRY | BATTALION; u.name = "Infantry"; u.hp = 100; u.speed = 50;
        u.men = u.full = 10; u.x = 300; u.y = 300;
    }
    notes[0].v[N_BODY] = SECOND;
    units[0].side = OWN;
    Unit &foe = units[1]; foe.side = ENEMY; foe.x = 600;
    int *body = player.v + P_SECOND;
    tick(); assert(body[P_MODE] == CLOSE_UP);
    tick(); assert(body[P_MODE] == FIGHT && orders == 1 && tx == 600 && ty == 300);
    foe.side = 0;
    tick(); assert(body[P_MODE] == FIGHT && orders == 1 && tx == 600 && ty == 300);
    foe.side = ENEMY; foe.x = foe.y = 0; foe.men = 1;
    tick(); assert(orders == 1 && tx == 0 && ty == 0); // A real target at the origin remains valid.
    foe.men = 10; foe.hp = 10;
    tick(); assert(orders == 1 && tx == 3200 && ty == 2400); // Sweep even when hurry clears contact.
    foe.side = 0;
    tick(0); assert(orders == 1 && tx == 3200 && ty == 2400);
    tick(0); assert(body[P_MODE] == MARCH && orders == 0);
}

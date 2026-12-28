// Heroes with a leadership aura walk just behind the middle of the troops that gain most from it. Different leaderships
// multiply, so several leaders over the same troops are right. A hero leads while he fights as well (only the Drummer Troll
// does not), but in front of everybody is where heroes die, so from his place he fights only what he can reach. A hurt one
// goes to a Well, or home, and comes back.
struct Leadership { const char *who; int level; float reach; int kinds; const char *only; };
// from the hero ini files and experiencelevels.ini: the level that unlocks the aura, its radius, and whom it reaches
static const Leadership LEADERSHIPS[] = {
    {"GondorBoromir", 4, 200, INFANTRY | CAVALRY, 0}, {"GondorFaramir", 5, 150, INFANTRY | CAVALRY, 0},
    {"GondorGandalf", 4, 200, INFANTRY | CAVALRY, 0}, {"GondorAragorn", 4, 200, INFANTRY | CAVALRY, 0},
    {"RohanTheoden", 1, 200, INFANTRY | CAVALRY, 0}, {"RohanEomer", 4, 200, CAVALRY, 0},
    {"IsengardLurtz", 5, 200, INFANTRY | CAVALRY, 0}, {"IsengardSaruman", 1, 200, TROOPS, 0},
    {"IsengardSharku", 3, 200, CAVALRY, 0}, {"MordorGothmog", 4, 200, INFANTRY, "MordorFighter"},
    {"MordorWitchKing", 1, 500, TROOPS, 0}, {"MordorDrummerTroll", 1, 320, INFANTRY | MONSTER, 0},
    // no aura, so never old enough for one: they fight beside the troops and leave when they are hurt, like a leader who is too young
    {"RohanLegolas", 99, 200, INFANTRY | CAVALRY, 0}, {"RohanGimli", 99, 200, INFANTRY | CAVALRY, 0}, {"RohanEowyn", 99, 200, INFANTRY | CAVALRY, 0}, {"RohanTreeBerd", 99, 200, INFANTRY | CAVALRY, 0}};
static const Leadership *leadership_of(const Unit *u) {
    for (int i = 0; i < sizeof(LEADERSHIPS) / sizeof(LEADERSHIPS[0]); ++i) if (named(u, LEADERSHIPS[i].who)) return &LEADERSHIPS[i];
    return 0;
}
static int is_led(const Unit *u, const Leadership *l) {
    return u->kind & l->kinds && !(u->kind & (HERO | SIEGE)) && !named(u, "Mumak") && !named(u, "Drummer") && (l->only == 0 || named(u, l->only) || named(u, "MordorArcher"));
}
// Units that lead: v[0] the battalion in the middle of their group, v[1] where it was a second ago, v[2] where he was sent, v[3] a state
static int pack(float x, float y) { return whole(x) << 16 | whole(y); }
static float packed_x(int at) { return (float)(at >> 16); }
static float packed_y(int at) { return (float)(at & 0xFFFF); }
struct LedGroup { Unit *centre; float x, y, ahead_x, ahead_y; };   // its middle, and how far it will walk in the next seconds
static float gain(const Unit *u) { return (u->kind & MONSTER ? 2.0f : 1.0f) * u->men / u->full * (u->fighting ? 5.0f : 1.0f) * (u->side == ALLY ? 0.5f : 1.0f); }
static LedGroup group_for(Unit *h, const Leadership *l, int leading) {
    enum { MOST = 400 };
    float reach = 25 * h->speed, soon = 12 * h->speed;       // farther than 25 seconds away an army is not his to join: he would go alone
    static const float AHEAD = 2.5f;                         // seconds he aims in front of a walking group, or he trails behind it
    Unit *near_him[MOST], *u;
    float gains[MOST];
    LedGroup g = {0, 0, 0, 0, 0};
    Note *n = note(h);
    int count = 0, i, k;
    for (u = 0; (u = next(u, FRIEND, TROOPS)) != 0;) {
        if (count == MOST || u->kind & HERO || u->inside || distance(h, u) > reach + l->reach || (leading && !is_led(u, l))) continue;
        near_him[count] = u;                                 // without an aura yet he needs kills, and those are safest beside archers
        gains[count++] = gain(u) * (!leading && u->kind & ARCHER ? 1.5f : 1.0f);
    }
    float most = 2.0f, sum = 0;                              // less than two battalions are no army to join
    for (i = 0; i < count; ++i) {
        u = near_him[i];
        float all = 0, away = distance(h, u);
        if (away > reach) continue;
        for (k = 0; k < count; ++k) {
            float dx = u->x - near_him[k]->x, dy = u->y - near_him[k]->y;
            if (dx * dx + dy * dy < l->reach * l->reach) all += gains[k];
        }
        all /= 1 + away / soon;
        if (u->id == n->v[0]) all *= 1.7f;                   // no running to and fro between two groups
        if (all > most) { most = all; g.centre = u; }
    }
    if (g.centre == 0) return g;
    for (k = 0; k < count; ++k)
        if (distance(g.centre, near_him[k]) < l->reach) { g.x += near_him[k]->x * gains[k]; g.y += near_him[k]->y * gains[k]; sum += gains[k]; }
    g.x /= sum; g.y /= sum;
    if (n->v[0] == g.centre->id) { g.ahead_x = (g.centre->x - packed_x(n->v[1])) * AHEAD; g.ahead_y = (g.centre->y - packed_y(n->v[1])) * AHEAD; }
    else say("leads", h, g.centre->id, whole(most * 10));
    n->v[0] = g.centre->id; n->v[1] = pack(g.centre->x, g.centre->y);
    return g;
}
// Takes him to his place: `back` from the middle of the group, away from the enemy or towards home, and `side` across that line
static void take_place(Unit *h, const LedGroup &g, float back, float side) {
    float bx, by, x = g.x, y = g.y, dx = 0, dy = 0, d;
    Unit *e = nearest(x, y, 500, ENEMY, ARMY | BUILDING);
    if (e) { dx = x - e->x; dy = y - e->y; } else if (base_of(me(), &bx, &by)) { dx = bx - x; dy = by - y; }
    d = root(dx * dx + dy * dy);
    if (d > 1) { dx /= d; dy /= d; x += dx * back - dy * side; y += dy * back + dx * side; }
    d = distance(h, x, y);
    x += g.ahead_x; y += g.ahead_y;
    Note *n = note(h);                                       // no new order for a small change while he is still on his way
    float gx = packed_x(n->v[2]), gy = packed_y(n->v[2]), change = root((gx - x) * (gx - x) + (gy - y) * (gy - y));
    if (h->order != MOVING && d < (!e ? 160.0f : ruled() ? 110.0f : 60.0f)) { x = h->x; y = h->y; }    // with no enemy near he does not follow every step
    else if (d < 60 && g.ahead_x * g.ahead_x + g.ahead_y * g.ahead_y < 60 * 60) { x = h->x; y = h->y; }
    else if (ruled() && h->order != MOVING && change < 160 && distance(h, gx, gy) < 160) { x = h->x; y = h->y; }     // the middle of a fight moves about; he need not dance
    else if (h->order == MOVING && change < 120 && distance(h, gx, gy) > 60) { x = gx; y = gy; }
    n->v[2] = pack(x, y);
    hold(h, x, y);
}
static float hit_points(float x, float y, float radius, int sides) {
    float hp = 0;
    for (Unit *u = 0; (u = next(u, sides, ARMY)) != 0;) if (distance(u, x, y) < radius) hp += u->hp;
    return hp;
}
// Where a hurt hero goes: the nearest Well, or his own or an ally's citadel, but neither into nor through a crowd of enemies
static int safe_place(const Unit *h, float *x, float *y) {
    float least = 0;
    int found = 0;
    for (Unit *b = 0; (b = next(b, FRIEND, BUILDING)) != 0;) {
        float cx, cy, d = distance(h, b), way = d > 300 ? 300 / d : 1;
        if (!(b->kind & HEALER) && !(base_of(b->player, &cx, &cy) && distance(b, cx, cy) < 5)) continue;
        d += 30 * men_near(b->x, b->y, 400, ENEMY, ARMY) + 30 * men_near(h->x + (b->x - h->x) * way, h->y + (b->y - h->y) * way, 250, ENEMY, ARMY);
        if (b->kind & HEALER) d -= 300;                      // heals four times as fast
        if (!found || d < least) { found = 1; least = d; *x = b->x; *y = b->y; }
    }
    return found;
}
static void leaders() {
    enum { READY_TO_FIGHT, HURT, FLED };
    for (Unit *h = 0; (h = next(h, OWN, HERO)) != 0;) {
        const Leadership *l = leadership_of(h);
        if (l == 0 || h->inside) continue;
        Note *n = note(h);
        int leading = h->level >= l->level, state = n->v[3];
        int roams = h->kind & FLYER;                         // out of reach for most, and his aura is wide: he may dive at whoever fights the troops
        float theirs = hit_points(h->x, h->y, 350, ENEMY), ours = hit_points(h->x, h->y, 350, FRIEND);
        if (state == READY_TO_FIGHT) {
            if (h->health < 0.5f || (h->health < 0.75f && theirs > ours)) state = HURT;
            else if (theirs > 4 * ours && theirs > 1000) state = FLED;
            if (state) say(state == HURT ? "hurt" : "outnumbered", h, whole(h->health * 100), whole(100 * theirs / ours));
        } else if (h->health > 0.9f && (state == HURT || theirs == 0)) { say("fit_again", h, state, 0); state = READY_TO_FIGHT; }
        n->v[3] = state;
        if (state) {
            float x, y;
            if (!safe_place(h, &x, &y)) release(h);
            else if (claim(h, 3) && (distance(h, x, y) > 150 || h->order == MOVING)) hold(h, x, y);
            continue;
        }
        LedGroup g = group_for(h, l, leading);
        if (g.centre == 0 && leading) g = group_for(h, l, leading = 0);   // no riders for Eomer or Sharku: then he is a fighter like another
        float x, y;
        if (g.centre == 0) {                                 // the next army gathers at home, and he with it
            if (theirs > ours) { n->v[3] = FLED; say("alone", h, whole(h->health * 100), whole(100 * theirs / ours)); }
            else if (theirs > 0 || !base_of(me(), &x, &y)) release(h);
            else if (claim(h, 3) && distance(h, x, y) > 350) hold(h, x, y);
            continue;
        }
        if (!claim(h, 3) || h->order == USING_ABILITY) continue;
        Unit *e = nearest(g.x, g.y, 450, ENEMY, ARMY), *target = unit(h->target), *best = 0;
        float place = distance(h, g.x, g.y);
        if (e == 0) {                                        // only walls left to hit
            Unit *wall = unit(g.centre->target);
            if (wall && wall->side == ENEMY && place < l->reach && attack(h, wall)) continue;
        } else if (place < (roams ? 300.0f : leading ? 110.0f : 180.0f)) {
            // Leading, he fights from his place; to gain levels he may go for whoever is among the troops, and anyone for a dying hero
            for (e = 0; (e = next(e, ENEMY, ARMY)) != 0;) {
                float d = distance(h, e);
                if (d > h->range + 40 && d > (roams ? 400 : 200)) continue;
                if (can_hit(h, e) || (e->kind & HERO && e->hp < 350 && d < 200) || ((!leading || roams) && distance(e, g.x, g.y) < (roams ? 250 : 150)))
                    if (best == 0 || e == target || (best != target && d < distance(h, best))) best = e;
            }
            if (best && attack(h, best)) continue;
        }
        take_place(h, g, leading ? 60.0f : 20.0f, 0);
    }
}

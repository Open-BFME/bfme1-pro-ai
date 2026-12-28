// Riders kill by riding over people, not by standing among them. A battalion rides through soft infantry to a point behind
// it, turns and rides again. It breaks off in front of spears and crowds, and heals at a Well when half of it is gone.
// Riders whom the scripts leave standing about go for the enemy's farms.
// What is soft is not in a list: trample() and spikes() know the armour, the formation, the leaders beside them and the wedge.
enum { FREE, RIDING, STEPPING_BACK, HEALING };                  // note 0; note 1 since when; note 2 where to; note 3 the farm it raids
static int spot(float x, float y) { return whole(x) << 16 | whole(y); }
static float spot_x(int s) { return (float)(s >> 16); }
static float spot_y(int s) { return (float)(s & 0xFFFF); }
enum { RIDER = 140, BATTALION_OF_FOOT = 350 };                  // about what they cost
static float least(float a, float b) { return a < b ? a : b; }

// Gold it brings to ride from where u is to (x, y): what is trampled, less what spears do on the way and swords at the end
static float ride_value(const Unit *u, float x, float y) {
    float length = distance(u, x, y), dx = (x - u->x) / length, dy = (y - u->y) / length, rider = u->hp / u->men, gain = 0, harm = 0;
    for (Unit *e = 0; (e = next(e, ENEMY, ARMY)) != 0;) {
        if (e->kind & FLYER || e->inside) continue;
        float ex = e->x - u->x, ey = e->y - u->y, along = ex * dx + ey * dy, aside = ex * dy - ey * dx;
        if (aside < 0) aside = -aside;
        float met = along < 0 || along > length || aside > 80 ? 0 : aside < 40 ? 1.0f : 0.5f;
        if (e->kind & INFANTRY && !(e->kind & HERO)) {
            gain += met * e->men * least(1, trample(u, e) / (e->hp / e->men)) * BATTALION_OF_FOOT / e->full;
            harm += met * e->men * least(1, spikes(e, u) / rider) * RIDER;
        } else if (met > 0) harm += e->kind & CAVALRY ? e->men * 20.0f : RIDER;      // cannot be ridden down, and hits hard
        if (!(e->kind & ARCHER) && distance(e, x, y) < 110) harm += e->men * least(1, 2 * damage(e, u) / rider) * RIDER;
    }
    return gain - 1.5f * harm;
}
static void ride(Unit *u, Note *n, int state, float x, float y) {
    n->v[0] = state; n->v[1] = frame(); n->v[2] = spot(x, y);
    if (!claim(u, 3)) { n->v[0] = FREE; return; }
    if (state == RIDING) set_formation(u, named(u, "Warg") ? 0 : 1);         // the wedge; the wargs' first formation is theirs
    move(u, x, y);
}
// Blows that u can take from everybody around before he is dead, shared with the friends who fight beside him
static float blows_left(const Unit *u, float *from_x, float *from_y) {
    float bite = 0, x = 0, y = 0;
    for (Unit *e = 0; (e = next(e, ENEMY, ARMY)) != 0;) {
        if (e->kind & (FLYER | ARCHER) || e->inside || distance(e, u) > 170) continue;
        float b = e->men * damage(e, u);
        bite += b; x += b * e->x; y += b * e->y;
    }
    if (bite <= 0) return 1000;
    *from_x = x / bite; *from_y = y / bite;
    return u->hp / bite * men_near(u->x, u->y, 170, FRIEND, ARMY) / u->men;
}
static int step_back(Unit *u, Note *n, float from_x, float from_y, float far) {
    float d = distance(u, from_x, from_y), dx = d > 1 ? (u->x - from_x) / d : 1, dy = d > 1 ? (u->y - from_y) / d : 0;
    static const float TURN[5][2] = {{1, 0}, {0.7f, 0.7f}, {0.7f, -0.7f}, {0, 1}, {0, -1}};      // straight back, or as near to it as there is a way
    for (int i = 0; i < 5; ++i) {
        float x = u->x + far * (dx * TURN[i][0] - dy * TURN[i][1]), y = u->y + far * (dx * TURN[i][1] + dy * TURN[i][0]);
        if (!reachable(u, x, y) || nearest(x, y, 150, ENEMY, ARMY)) continue;
        ride(u, n, STEPPING_BACK, x, y);
        return 1;
    }
    return 0;
}
static void horse_archers(Unit *u, Note *n) {
    set_formation(u, 1);
    if (n->v[0] == STEPPING_BACK && distance(u, spot_x(n->v[2]), spot_y(n->v[2])) > 40 && frame() - n->v[1] < 15) { claim(u, 2); move(u, spot_x(n->v[2]), spot_y(n->v[2])); return; }
    if (n->v[0] == STEPPING_BACK) { n->v[0] = FREE; release(u); }
    Unit *close = 0;
    for (Unit *e = 0; (e = next(e, ENEMY, TROOPS | HERO)) != 0;)
        if (!(e->kind & (ARCHER | FLYER)) && !e->inside && distance(e, u) < 110 && (!close || distance(e, u) < distance(close, u))) close = e;
    if (close && men_near(u->x, u->y, 110, FRIEND, INFANTRY) < close->men && step_back(u, n, close->x, close->y, 160)) say("keeps_away", u, close->id, close->men);
}
// The enemy's farms it has seen, in the player's notes: they stay where they are, whether somebody looks or not
static Unit *farm_at(int s) {
    Unit *b = nearest(spot_x(s), spot_y(s), 60, ENEMY, BUILDING);
    return b && (named(b, "Farm") || named(b, "LumberMill") || named(b, "SlaughterHouse")) ? b : 0;
}
static void remember_farms(PlayerNote *p) {
    int i, j;
    for (i = 0; i < 16; ++i) if (p->v[i] && visible(spot_x(p->v[i]), spot_y(p->v[i])) && !farm_at(p->v[i])) p->v[i] = 0;
    for (Unit *b = 0; (b = next(b, ENEMY, BUILDING)) != 0;) {
        int s = spot(b->x, b->y), known = 0, free = -1;
        if (!farm_at(s)) continue;
        for (j = 0; j < 16; ++j) { if (p->v[j] == s) known = 1; if (p->v[j] == 0) free = j; }
        if (!known && free >= 0) p->v[free] = s;
    }
}
static int next_farm(const Unit *u, const PlayerNote *p) {
    int best = 0;
    for (int i = 0; i < 16; ++i) if (p->v[i] && (best == 0 || distance(u, spot_x(p->v[i]), spot_y(p->v[i])) < distance(u, spot_x(best), spot_y(best)))) best = p->v[i];
    return best;
}
static void raid(Unit *u, Note *n, PlayerNote *p) {          // n->v[1] is the last second it was busy, and then the second it left
    enum { IDLE_FOR = 40, TRIP = 300 };
    if (n->v[3] == 0) {
        if (u->order != IDLE && u->order != GUARDING || u->fighting || nearest(u->x, u->y, 500, ENEMY, ARMY)) { n->v[1] = frame(); if (u->claimed) release(u); return; }
        if (frame() - n->v[1] < IDLE_FOR || (n->v[3] = next_farm(u, p)) == 0 || !claim(u, 3)) { if (u->claimed) release(u); return; }
        say("raids", u, whole(distance(u, spot_x(n->v[3]), spot_y(n->v[3]))), 0);
        n->v[1] = frame();
    }
    int known = 0;
    for (int i = 0; i < 16; ++i) if (p->v[i] == n->v[3]) known = 1;
    if (!known && n->v[3]) say("farm_gone", u, frame() - n->v[1], 0);
    if (!known) n->v[3] = next_farm(u, p);
    if (n->v[3] == 0 || frame() - n->v[1] > TRIP || !claim(u, 3)) { n->v[3] = 0; n->v[1] = frame(); release(u); return; }
    Unit *farm = farm_at(n->v[3]);
    if (farm) attack(u, farm); else move(u, spot_x(n->v[3]), spot_y(n->v[3]));
}
// The nearest siege engine that these riders can hack to pieces before its guards have killed half of them
static Unit *engine_near(const Unit *u) {
    enum { FAR = 1100 };
    Unit *best = 0;
    float least = FAR;
    for (Unit *m = 0; (m = next(m, ENEMY, SIEGE)) != 0;) {
        float d = distance(u, m), bite = 0, blow = u->men * damage(u, m);
        if (d > least || m->inside || blow <= 0) continue;
        for (Unit *e = 0; (e = next(e, ENEMY, ARMY)) != 0;) if (!(e->kind & (FLYER | SIEGE)) && !e->inside && distance(e, m) < 200) bite += e->men * damage(e, u);
        if (m->hp / blow * bite > 0.5f * u->hp || !reachable(u, m->x, m->y)) continue;
        best = m; least = d;
    }
    return best;
}
static void cavalry() {
    enum { SEE = 450, RUN_UP = 80, BEYOND = 150, WORTH_IT = 100 };
    PlayerNote *p = player_note();
    remember_farms(p);
    for (Unit *u = 0; (u = next(u, OWN, CAVALRY)) != 0;) {
        if (!(u->kind & BATTALION) || u->kind & INFANTRY || u->inside) continue;       // riders with foot among them walk
        Note *n = note(u);
        if (u->kind & ARCHER) { horse_archers(u, n); continue; }
        float strength = u->men * u->health / u->full, x = spot_x(n->v[2]), y = spot_y(n->v[2]);
        int age = frame() - n->v[1];
        if (n->v[0] == HEALING || (strength < 0.5f && !(u->kind & SUMMONED))) {
            Unit *well = nearest(u->x, u->y, 4000, FRIEND, HEALER);
            if (well && strength < 0.95f && (n->v[0] != HEALING || age < 500)) {
                if (n->v[0] != HEALING) { say("heals", u, whole(100 * strength), whole(distance(u, well))); n->v[0] = HEALING; n->v[1] = frame(); }
                if (claim(u, 3) && distance(u, well) > 130) move(u, well->x, well->y);
                continue;
            }
            if (n->v[0] == HEALING) { say("healed", u, whole(100 * strength), age); n->v[0] = FREE; release(u); }
        }
        if (n->v[0] == RIDING || n->v[0] == STEPPING_BACK) {
            int far = distance(u, x, y) > 50 && age < 40;
            // new spears on the way: stop before them, not in them
            if (far && n->v[0] == RIDING && ride_value(u, x, y) < -WORTH_IT) { say("brakes", u, whole(distance(u, x, y)), 0); far = 0; }
            if (far) { if (claim(u, 3)) move(u, x, y); else n->v[0] = FREE; continue; }
            n->v[0] = FREE;
        }
        Unit *engine = engine_near(u);
        if (engine && claim(u, 3)) { if (u->target != engine->id && u->order != ATTACKING) say("engine", u, engine->id, whole(distance(u, engine))); attack(u, engine); continue; }
        float best = WORTH_IT, bx = 0, by = 0;
        Unit *over = 0;
        for (Unit *e = 0; (e = next(e, ENEMY, INFANTRY)) != 0;) {
            float d = distance(u, e);
            if (d < RUN_UP || d > SEE || e->inside || e->kind & HERO) continue;
            float ex = e->x + (e->x - u->x) / d * BEYOND, ey = e->y + (e->y - u->y) / d * BEYOND, value = ride_value(u, ex, ey) * (1 - d / 1000);
            if (value > best && reachable(u, ex, ey)) { best = value; bx = ex; by = ey; over = e; }
        }
        if (over) { say("rides_over", u, over->id, whole(best)); ride(u, n, RIDING, bx, by); continue; }
        float left = blows_left(u, &x, &y);
        if (left < 5) {
            if (step_back(u, n, x, y, 260)) say("steps_back", u, whole(left * 10), u->fighting);
            for (int i = 0; i < 16; ++i) if (n->v[3] && p->v[i] == n->v[3]) p->v[i] = 0;     // guarded: another farm, until this one is seen again
            n->v[3] = 0;
        } else if (!ruled()) raid(u, n, p);                  // the general has squads for that
    }
}

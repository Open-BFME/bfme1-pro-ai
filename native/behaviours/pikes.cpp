// Spears against horses. When riders come near something soft (archers, siege engines, heroes), the nearest free battalion of
// spears walks into the way, forms the porcupine, block or shield wall just before they arrive, and opens it again to move.
// Riders who are already in the fight are attacked instead. Until then, once the enemy has shown riders, one battalion of
// spears and one of Haradrim walk beside each siege engine and Mumak. Combined battalions have no such formation and are left
// to the scripts.
enum { P_RIDER, P_CHANGED, P_NEAR, P_JOB };                  // note: the rider it answers, frame of the last change of formation, frame a rider was near, job
enum { P_FREE, P_ANSWERS, P_ESCORTS };
enum { FORM_UP = 230 };                                     // riders cover that in two and a half seconds: time to form up
static int rides(const Unit *u) {                            // the Eye of Sauron and the Witch-king in the air are fast heroes as well
    return u->kind & CAVALRY || ((u->kind & (HERO | FLYER)) == HERO && u->range > 0 && u->speed > 75 && !named(u, "FellBeast"));
}
static void form(Unit *u, int formation) {                   // never twice within three seconds
    Note *n = note(u);
    if (u->formation == formation || (n->v[P_CHANGED] && frame() - n->v[P_CHANGED] < 15) || !set_formation(u, formation)) return;
    n->v[P_CHANGED] = frame();
    if (formation) { Unit *r = unit(n->v[P_RIDER]); say("up", u, r ? whole(distance(u, r)) : -1, 0); }
}
static int spears(const Unit *u) { return u->kind & PIKE && u->formation >= 0; }
static int throwers(const Unit *u) { return named(u, "Haradrim"); }
static Unit *free_one(int (*sort)(const Unit *), float x, float y, float radius, const Unit *rider) {
    Unit *best = 0;
    for (Unit *u = 0; (u = next(u, OWN, INFANTRY)) != 0;) {
        if (!sort(u) || u->inside || note(u)->v[P_RIDER] || distance(u, x, y) > radius) continue;
        if (u->fighting && !(rider && distance(u, rider) < FORM_UP)) continue;     // it has its hands full
        radius = distance(u, x, y); best = u;
    }
    return best;
}
static void pikes() {
    enum { SEEN = 350, HELP = 400, BESIDE = 60, CONTACT = 70, PATIENCE = 15, ESCORT = 900, LOOSE = 90 };
    Unit *u, *r;
    PlayerNote *p = player_note();                           // 0: the enemy has shown riders
    for (u = 0; (u = next(u, OWN, INFANTRY)) != 0;) note(u)->v[P_RIDER] = 0;
    for (r = 0; (r = next(r, ENEMY, CAVALRY | HERO)) != 0;) {
        if (!rides(r)) continue;
        if (r->kind & CAVALRY) p->v[0] = 1;
        Unit *prey = nearest(r->x, r->y, SEEN, FRIEND, ARCHER | SIEGE | HERO | WORKER);
        u = prey ? free_one(spears, prey->x, prey->y, HELP, r) : free_one(spears, r->x, r->y, FORM_UP, r);
        if (!u || !claim(u, 3)) continue;
        Note *n = note(u);
        n->v[P_RIDER] = r->id; n->v[P_NEAR] = frame();
        if (n->v[P_JOB] != P_ANSWERS) { n->v[P_JOB] = P_ANSWERS; say("answers", u, r->id, prey ? prey->id : 0); }
        float d = distance(u, r), gap = prey ? distance(r, prey) : 0;
        if (r->fighting && gap < CONTACT && d > CONTACT) { form(u, 0); attack(u, r); continue; }
        if (gap > 1) {
            float beside = gap / 2 < BESIDE ? gap / 2 : (float)BESIDE, x = prey->x + (r->x - prey->x) * beside / gap, y = prey->y + (r->y - prey->y) * beside / gap;
            float way = distance(u, x, y);
            if (way > 45 && d > CONTACT && way / u->speed < distance(r, x, y) / r->speed) { if (way > 80) form(u, 0); move(u, x, y); continue; }
        }
        if (d < FORM_UP) form(u, 1);
        if (d < CONTACT) attack(u, r); else if (u->order == MOVING) stop(u);
    }
    if (p->v[0]) for (Unit *ward = 0; (ward = next(ward, OWN, SIEGE | MONSTER)) != 0;) {
        if (ward->kind & MONSTER && (ruled() || !named(ward, "Mumak"))) continue;      // a general's Mumakil walk with his army, and an order for every step beside them ate up half of all
        for (int sort = 0; sort < 2; ++sort) {
            u = free_one(sort ? throwers : spears, ward->x, ward->y, ESCORT, 0);
            if (!u || !claim(u, 3)) continue;
            Note *n = note(u);
            n->v[P_RIDER] = ward->id;                        // taken
            if (n->v[P_JOB] != P_ESCORTS) { n->v[P_JOB] = P_ESCORTS; say("escorts", u, ward->id, 0); }
            if (distance(u, ward) > LOOSE) { if (sort == 0) form(u, 0); move(u, ward->x, ward->y); }
            else if (u->order == MOVING && ward->order != MOVING) guard(u, u->x, u->y);
        }
    }
    for (u = 0; (u = next(u, OWN, INFANTRY)) != 0;) {
        Note *n = note(u);
        if (n->v[P_JOB] == P_FREE || n->v[P_RIDER]) continue;
        if (n->v[P_JOB] == P_ANSWERS && frame() - n->v[P_NEAR] < PATIENCE) { claim(u, 3); continue; }
        if (spears(u) && !u->fighting) form(u, 0);           // in a fight that is for `shields` to say
        n->v[P_JOB] = P_FREE;
        release(u);
    }
}

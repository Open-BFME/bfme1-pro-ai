// Berserkers go in pairs: at siege engines, workers and lone orc or archer battalions, and at buildings nobody guards. One of
// them does as much to a building as a whole Uruk battalion and dies in seconds in a big fight, so they stay out of those.
static int quiet_place(float x, float y, int most) {
    if (men_near(x, y, 250, ENEMY, CAVALRY | MONSTER | PIKE) || nearest(x, y, 250, ENEMY, HERO)) return 0;
    return towers_near(x, y) < 2 && men_near(x, y, 250, ENEMY, ARMY) <= most;
}
static int earns_or_trains(const Unit *b) {                 // not walls, ruins and rocks
    static const char *NAMES[] = {"Farm", "LumberMill", "SlaughterHouse", "Furnace", "Pit", "Barracks", "Stable", "ArcherRange", "Armory", "Forge", "TrollCage", "Palace", "MumakilPen"};
    for (int i = 0; i < sizeof(NAMES) / sizeof(NAMES[0]); ++i) if (named(b, NAMES[i])) return 1;
    return 0;
}
enum { PAIR = 2 };
static int mates_at(const Unit *u, int target) {
    int mates = 0;
    for (Unit *o = 0; (o = next(o, OWN, INFANTRY)) != 0;) if (o != u && named(o, "Beserker") && note(o)->v[0] == target) ++mates;
    return mates;
}
static int way_to(const Unit *u, float x, float y) {         // no way ends inside a building, so ask for a spot in front of it
    float d = distance(u, x, y) + 1;
    return d < 90 || reachable(u, x + (u->x - x) * 90 / d, y + (u->y - y) * 90 / d);
}
static void berserkers() {
    for (Unit *u = 0; (u = next(u, OWN, INFANTRY)) != 0;) {
        if (!named(u, "Beserker") || u->inside) continue;    // spelled like this in the ini files
        Note *n = note(u);
        Unit *t = unit(n->v[0]);
        if (t && !quiet_place(t->x, t->y, 30)) { say("too_many", u, t->id, men_near(t->x, t->y, 250, ENEMY, ARMY)); t = 0; }
        if (t == 0) {
            float most = 0;
            for (Unit *e = 0; (e = next(e, ENEMY, SIEGE | WORKER | INFANTRY | BUILDING)) != 0;) {
                float d = distance(u, e);
                if (d > 900 || e->inside || (e->kind & BUILDING && !earns_or_trains(e)) || !quiet_place(e->x, e->y, 12)) continue;
                int mates = mates_at(u, e->id);
                if (mates >= PAIR || !way_to(u, e->x, e->y)) continue;
                float value = (e->kind & SIEGE ? 3.0f : 1.5f) * (mates ? 2 : 1) / (300 + d);
                if (value > most) { most = value; t = e; }
            }
            n->v[0] = t ? t->id : 0;
            if (t) { say("target", u, t->id, whole(distance(u, t))); say(t->name, t, t->men, whole(t->hp)); }
        }
        if (t == 0) release(u);
        else if (claim(u, 3)) attack(u, t);
    }
}

// Archers belong behind the soldiers. When melee comes at a battalion of archers that stands in front of its own soldiers or
// spears, it steps back behind them and they take over. Not when the enemy is in between: then running only costs shots.
// Which enemy they shoot is left to the engine: in trials every rule for it did worse, also one common target for all.
static int strikes(const Unit *u) { return u->kind & (BATTALION | MONSTER) && (!(u->kind & (ARCHER | SIEGE | FLYER)) || named(u, "Combo")); }
static Unit *striker(const Unit *u, float radius) {
    Unit *best = 0;
    for (Unit *e = 0; (e = next(e, ENEMY, TROOPS)) != 0;) if (strikes(e) && distance(e, u) < radius) { best = e; radius = distance(e, u); }
    return best;
}
static void archers() {
    enum { NEAR = 170, COVER = 300, BEHIND = 90, SECONDS = 4 };
    for (Unit *u = 0; (u = next(u, OWN, ARCHER)) != 0;) {
        if (u->kind & HERO || !(u->kind & BATTALION) || u->inside || named(u, "Combo")) continue;   // a combined one has its soldiers in front
        Note *n = note(u);                                   // the spot behind them, and the frame it went there
        if (n->v[2]) {
            if (frame() - n->v[2] < SECONDS * 5 && distance(u, (float)n->v[0], (float)n->v[1]) > 30) { claim(u, 2); continue; }
            release(u);
            n->v[2] = 0;
        }
        Unit *e = striker(u, NEAR), *cover = 0;
        if (!e) continue;
        float least = COVER;
        for (Unit *f = 0; (f = next(f, FRIEND, INFANTRY)) != 0;) if (strikes(f) && f->men * 2 > f->full && distance(f, u) < least) { least = distance(f, u); cover = f; }
        if (!cover) continue;
        float d = distance(cover, e);
        if (d < distance(u, e)) continue;                    // the soldiers are in front already
        float x = cover->x + (cover->x - e->x) * BEHIND / d, y = cover->y + (cover->y - e->y) * BEHIND / d;
        if ((x - u->x) * (e->x - u->x) + (y - u->y) * (e->y - u->y) > 0 || !claim(u, 2) || !move(u, x, y)) continue;
        n->v[0] = whole(x); n->v[1] = whole(y); n->v[2] = frame();
        say("steps_back", u, e->id, cover->id);
    }
}

// Hits what cannot take much: buildings going up (their health grows with the work, and a hit sets the work back) and ruins.
// The nearest battalion that is not in a fight goes, riders from 400 away and foot from 200, if few defend the place.
static void half_built() {
    Unit *u, *b;
    for (u = 0; (u = next(u, OWN, INFANTRY | CAVALRY)) != 0;) {       // what came of the last ones
        Note *n = note(u);
        if (n->v[0] == 0) continue;
        b = unit(n->v[0]);
        if (b && b->health <= 0.5f && frame() < n->v[1]) continue;
        say(b == 0 ? "destroyed" : b->health > 0.5f ? "finished" : "gave_up", u, n->v[0], frame() - n->v[2]);
        n->v[0] = 0;
    }
    for (b = 0; (b = next(b, ENEMY, BUILDING)) != 0;) {
        if (b->health > 0.5f || b->hp > 1500 || named(b, "Wall") || named(b, "Floor") || named(b, "Upgrade") || named(b, "Elevator") || men_near(b->x, b->y, 250, ENEMY, TROOPS | HERO) > 8) continue;
        Unit *best = 0;
        float least = 400;
        for (u = 0; (u = next(u, OWN, INFANTRY | CAVALRY)) != 0;) {
            float d = distance(u, b);
            if (!(u->kind & BATTALION) || u->kind & ARCHER || u->inside || (u->fighting && u->target != b->id) || d >= (u->kind & CAVALRY ? 400 : 200) || d >= least) continue;
            best = u; least = d;
        }
        if (best == 0 || !claim(best, 2) || !attack(best, b)) continue;
        Note *n = note(best);
        if (n->v[0] != b->id) { n->v[0] = b->id; n->v[2] = frame(); say(b->name, best, b->id, whole(b->hp)); }
        n->v[1] = frame() + 15;
    }
}

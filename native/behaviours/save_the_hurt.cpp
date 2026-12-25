// A battalion that has lost seven in ten of its soldiers leaves the fight and walks to the nearest Well, or home.
// Each battalion does so once until it has recovered: a second walk would keep it from defending the place it went to.
static void save_the_hurt() {
    enum { FRESH, LEAVING, ARRIVED };
    for (Unit *u = 0; (u = next(u, OWN, BATTALION)) != 0;) {
        Note *n = note(u);
        int hurt = u->men * 10 < u->full * 3;
        if (!hurt) { if (n->v[0] == LEAVING) release(u); n->v[0] = FRESH; continue; }
        if (u->kind & SUMMONED || n->v[0] == ARRIVED || (n->v[0] == FRESH && !u->fighting) || u->inside) continue;
        float x, y;
        Unit *well = nearest(u->x, u->y, 5000, FRIEND, HEALER);
        if (well) { x = well->x; y = well->y; } else if (!base_of(me(), &x, &y)) continue;
        if (distance(u, x, y) < 200) {
            if (n->v[0] == LEAVING) { say("arrived", u, frame() - n->v[1], u->full); release(u); }
            n->v[0] = ARRIVED;
        } else if (claim(u, 3)) {
            if (n->v[0] == FRESH) n->v[1] = frame();
            n->v[0] = LEAVING;
            move(u, x, y);
        }
    }
}

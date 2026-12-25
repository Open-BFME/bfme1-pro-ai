// Soldiers and spears take their block, shield wall or porcupine as soon as they stand and fight, and open it again to walk.
// The block costs nothing but speed: in trials it cut their losses by a quarter to a half and they killed about as many.
// Those who run after archers stay open until they stand among them.
static void shields() {
    enum { X, Y, CHANGED, WALKED };                          // note: where it was a second ago, frame of the last change, seconds on the way
    enum { TOUCH = 75, FREE = 130, STILL = 15, CHANGE = 20 };
    for (Unit *u = 0; (u = next(u, OWN, INFANTRY)) != 0;) {
        if (u->formation < 0 || u->kind & (ARCHER | CAVALRY) || u->inside) continue;
        Note *n = note(u);
        int still = distance(u, (float)n->v[X], (float)n->v[Y]) < STILL, up = u->formation;
        int fights = u->fighting * 3 >= u->men, near = nearest(u->x, u->y, FREE, ENEMY, ARMY) != 0;
        n->v[X] = whole(u->x); n->v[Y] = whole(u->y);
        n->v[WALKED] = still || (fights && near) ? 0 : n->v[WALKED] + 1;
        if (n->v[CHANGED] && frame() - n->v[CHANGED] < CHANGE) continue;
        if (fights && (still || striker(u, TOUCH))) up = 1;
        else if (n->v[WALKED] > 1 || (!fights && !near)) up = 0;
        if (up != u->formation && set_formation(u, up)) n->v[CHANGED] = frame();
    }
}

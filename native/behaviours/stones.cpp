// Merry and Pippin throw stones from 200, which is all they are good for in a fight: throw, step back out of reach while the
// next stone is picked up, throw again. Note: 0 frame of the last throw, 1 stepping back until
static void stones() {
    for (Unit *u = 0; (u = next(u, OWN, HERO)) != 0;) {
        if ((!named(u, "Merry") && !named(u, "Pippin")) || u->inside) continue;
        Note *n = note(u);
        Unit *close = nearest(u->x, u->y, 110, ENEMY, INFANTRY | MONSTER | HERO), *best = 0;
        if (u->health < 0.4f || nearest(u->x, u->y, 350, ENEMY, CAVALRY)) { if (n->v[0]) { n->v[0] = n->v[1] = 0; release(u); } continue; }   // the scripts take him home
        float most = 0;
        for (Unit *e = 0; (e = next(e, ENEMY, INFANTRY | WORKER | HERO | SIEGE)) != 0;) {
            float d = distance(u, e);
            if (d > 300 || (e->kind & HERO && !named(e, "Merry") && !named(e, "Pippin"))) continue;
            float value = (e->id == u->target ? 1.5f : 1.0f) / (100 + d);
            if (value > most) { most = value; best = e; }
        }
        if (best == 0) { if (n->v[0]) { n->v[0] = n->v[1] = 0; release(u); } continue; }
        if (men_near(u->x, u->y, 300, ENEMY, ARMY) > 40 && men_near(u->x, u->y, 300, FRIEND, TROOPS) < 10) { release(u); n->v[0] = 0; continue; }
        if (!claim(u, 3)) continue;
        if (u->range < 100) { use(u, "Command_ToggleHobbitRockThrow"); continue; }
        if (frame() < n->v[1]) continue;                     // on his way back
        if (n->v[0] == 0) { n->v[0] = frame(); say("throws", u, best->id, whole(distance(u, best))); }
        if (close && frame() - n->v[0] >= 10) {
            float d = distance(u, close) + 1, x = u->x + (u->x - close->x) * 90 / d, y = u->y + (u->y - close->y) * 90 / d;
            if (reachable(u, x, y) && move(u, x, y)) { n->v[0] = 0; n->v[1] = frame() + 8; continue; }
        }
        attack(u, best);
    }
}

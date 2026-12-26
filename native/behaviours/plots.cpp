// Hold the farm plots on our half of the map. A farm that was burnt down leaves its plot empty for minutes: the scripts train
// a new battalion for it, and at the command point limit they cannot. So the nearest battalion with nothing to do walks there.
// An empty plot is built on as soon as somebody stands on it (script `raids`), an enemy's farm is torn down first.
enum { L_PLACES = 1, L_MOST = 7, L_NOT_BEFORE = 8 };         // player note: 0 done once, 1 to 7 the plots, 8 to 14 the frame before which nobody goes there again
static Unit *farm_on(float x, float y) {                     // it stands up to 140 from the mark
    for (Unit *b = 0; (b = next(b, ANYONE, BUILDING)) != 0;) if (distance(b, x, y) < 180 && (named(b, "Farm") || named(b, "LumberMill") || named(b, "SlaughterHouse") || named(b, "EntMoot"))) return b;
    return 0;
}
static void our_plots(PlayerNote *p) {                       // the scripts have a mark on each plot of the map; ours are those that no other base is nearer to
    float hx, hy, ex, ey, x, y;
    int n = 0;
    p->v[0] = 1;
    base_of(me(), &hx, &hy);
    for (int k = 21; k <= 38 && n < L_MOST; ++k) {
        char name[12] = {'N', 'X', 'D', 'e', 'f', 'S', 'p', 'o', 't', (char)('0' + k / 10), (char)('0' + k % 10), 0};
        if (!marker(name, &x, &y)) continue;
        float home = root((x - hx) * (x - hx) + (y - hy) * (y - hy));
        int ours = 1;
        for (int e = 0; e < 16; ++e) if (e != me() && base_of(e, &ex, &ey) && root((x - ex) * (x - ex) + (y - ey) * (y - ey)) < home) ours = 0;
        if (ours) p->v[L_PLACES + n++] = whole(x) << 16 | whole(y);
    }
    say("our_plots", 0, n, 0);
}
static void plots() {
    enum { MOST = 2, FAR = 1500, THERE = 60, GUARDS = 12, PATIENCE = 250, PAUSE = 150 };
    PlayerNote *p = player_note();
    float x, y;
    int k, sent = 0;
    Unit *u, *b;
    if (frame() < 300 || !base_of(me(), &x, &y)) return;
    if (p->v[0] == 0) our_plots(p);
    for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) {          // who is on his way; note: 0 the number of the plot, 1 since when
        Note *n = note(u);
        if (n->v[0] == 0) continue;
        k = n->v[0]; x = (float)(p->v[k] >> 16); y = (float)(p->v[k] & 0xFFFF);
        b = farm_on(x, y);
        int taken = b && b->side != ENEMY;
        if (taken || frame() - n->v[1] > PATIENCE || men_near(x, y, 400, ENEMY, ARMY) > GUARDS || men_near(u->x, u->y, 300, ENEMY, ARMY) > GUARDS || !claim(u, 2)) {
            say(taken ? "taken" : "gives_up", u, whole(distance(u, x, y)), frame() - n->v[1]);
            n->v[0] = 0; release(u);
            if (!taken) p->v[k - L_PLACES + L_NOT_BEFORE] = frame() + PAUSE;
            continue;
        }
        ++sent;
        if (b) attack(u, b); else if (distance(u, x, y) > THERE) move(u, x, y);
    }
    for (k = L_PLACES; k < L_PLACES + L_MOST && sent < MOST; ++k) {
        if (p->v[k] == 0 || frame() < p->v[k - L_PLACES + L_NOT_BEFORE]) continue;
        x = (float)(p->v[k] >> 16); y = (float)(p->v[k] & 0xFFFF);
        b = farm_on(x, y);
        if ((b && b->side != ENEMY) || men_near(x, y, 400, ENEMY, ARMY) > GUARDS) continue;
        Unit *best = 0;
        float least = FAR;
        for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) {
            float d = distance(u, x, y) * (u->kind & CAVALRY ? 0.6f : 1.0f);
            if (note(u)->v[0] == k) { best = 0; break; }     // somebody is going there
            if (d >= least || !(u->kind & BATTALION) || u->kind & SUMMONED || u->inside || u->fighting || note(u)->v[0] || u->men * 2 < u->full || (d > 500 && begins(u->team, "AI Attack"))) continue;
            if (men_near(u->x, u->y, 300, ENEMY, ARMY) > GUARDS || !reachable(u, x, y)) continue;
            least = d; best = u;
        }
        if (!best || !claim(best, 2)) continue;
        note(best)->v[0] = k; note(best)->v[1] = frame(); ++sent;
        say(b ? "burns" : "claims", best, whole(x), whole(y));
        move(best, x, y);
    }
}

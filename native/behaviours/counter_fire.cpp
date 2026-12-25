// Archers in a fight shoot the enemy their arrows hurt most among those they can hit from where they stand.
// They change target only for one that is clearly better, and not twice in five seconds: every new order costs them a shot.
static void counter_fire() {
    for (Unit *u = 0; (u = next(u, OWN, ARCHER)) != 0;) {
        if (u->kind & HERO || !u->fighting || u->inside || frame() < note(u)->v[0]) continue;
        Unit *best = 0;
        float most = 0, now = 0;
        for (Unit *e = 0; (e = next(e, ENEMY, ARMY)) != 0;) {
            if (distance(u, e) > u->range + 50 || !can_hit(u, e)) continue;
            float share = damage(u, e) / (e->hp / e->men);  // how much of one enemy a hit takes away
            if (share > 1) share = 1;
            if (e->id == u->target) now = share;
            if (share > most) { most = share; best = e; }
        }
        if (best && best->id != u->target && most > now * 1.3f && attack(u, best)) note(u)->v[0] = frame() + 25;
    }
}

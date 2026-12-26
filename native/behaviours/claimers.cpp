// The few soldiers who go out to claim a plot or burn a farm do not fight a lair's wargs or trolls for it: they walk away
// from the lair, homewards, and go on when the scripts send them to the next place.
static void claimers() {
    enum { SEEN = 260, WORTH = 8, AWAY = 75 };               // one warg beats eight soldiers without upgrades
    float hx, hy;
    if (!base_of(me(), &hx, &hy)) return;
    for (Unit *u = 0; (u = next(u, OWN, INFANTRY)) != 0;) {
        if (!(u->kind & BATTALION) || !(begins(u->team, "Economy") || begins(u->team, "NX Raid Foot") || begins(u->team, "Creep Hunters"))) continue;
        Note *n = note(u);
        int beasts = 0;
        for (Unit *e = 0; (e = next(e, ENEMY, ARMY)) != 0;) if (named(e, "Neutral") && distance(e, u) < SEEN) ++beasts;
        if (beasts && men_near(u->x, u->y, SEEN, OWN, TROOPS) < WORTH * beasts) {
            if (frame() > n->v[0]) say("leaves_a_lair", u, beasts, u->men);
            n->v[0] = frame() + AWAY;
        }
        if (n->v[0] <= frame()) { if (n->v[0]) { n->v[0] = 0; release(u); } continue; }
        if (claim(u, 3)) move(u, hx, hy);
    }
}

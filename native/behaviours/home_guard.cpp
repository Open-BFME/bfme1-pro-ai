// A few enemies among the houses: two Berserkers tear down a barracks in twenty seconds while the army stands on the other
// side of the castle, because they are too few to call it (`army` answers 22 and more). The nearest battalions that have
// nothing to fight go for them, enough to win. The same for farms, when somebody is near.
static int at_work(const Unit *e) {                          // is it among somebody's houses, or about to be?
    Unit *b = nearest(e->x, e->y, 230, FRIEND, BUILDING);
    return b && !named(b, "Wall") && !named(b, "Gate");
}
static float blows_to_fell(const Unit *u, const Unit *e) { float d = u->men * damage(u, e); return d > 0 ? e->hp / d : 1000; }
static void home_guard() {
    enum { FAR = 800, CROWD = 22, SLOWEST = 40 };
    Unit *u, *e;
    for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) {          // who is on such an errand stays on it until the enemy is dead or gone
        Note *n = note(u);
        if (n->v[0] == 0) continue;
        e = unit(n->v[0]);
        if (e && at_work(e) && men_near(e->x, e->y, 400, ENEMY, ARMY) < CROWD && claim(u, 2)) attack(u, e);
        else { n->v[0] = 0; release(u); }
    }
    for (e = 0; (e = next(e, ENEMY, TROOPS | SIEGE)) != 0;) {
        if (e->kind & FLYER || e->inside || !at_work(e) || men_near(e->x, e->y, 400, ENEMY, ARMY) >= CROWD) continue;
        float speed = 0;                                     // blows a second that are on their way to it, as shares of its life
        for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) if (note(u)->v[0] == e->id) speed += 1 / blows_to_fell(u, e);
        while (speed < 0.25f) {                              // four blows and it is over
            Unit *best = 0;
            float least = FAR;
            for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) {
                float d = distance(u, e);
                if (!(u->kind & (BATTALION | MONSTER)) || u->inside || u->fighting || note(u)->v[0] || d >= least || blows_to_fell(u, e) > SLOWEST) continue;
                best = u; least = d;
            }
            if (!best || !claim(best, 2)) break;
            note(best)->v[0] = e->id;
            say("throws_out", best, e->id, whole(least));
            attack(best, e);
            speed += 1 / blows_to_fell(best, e);
        }
    }
}

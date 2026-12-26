// Enemies are in the base: whoever waits there for the next push gathers at the hero statue (or in front of the keep, under
// its archers) and strikes as one body, instead of running at them one battalion at a time.
static void home_line() {
    enum { STATE, SINCE, GATHERING = 1, STRIKING };
    enum { YARD = 900, CALLED = 1300, LINE = 250, MEET = 330 };
    int *p = player_note()->v, total = 0, close = 0;
    float hx, hy, x = 0, y = 0, d;
    Unit *u;
    if (!base_of(me(), &hx, &hy)) return;
    Spot foe = foes_near(hx, hy, YARD);
    if (foe.found < FEW) p[STATE] = 0;
    else {
        Unit *statue = 0;
        for (u = 0; (u = next(u, OWN, BUILDING)) != 0;) if (named(u, "HeroStatue") && distance(u, hx, hy) < 600) statue = u;
        d = gap(hx, hy, foe.x, foe.y); if (d < 1) d = 1;
        x = statue ? statue->x : hx + (foe.x - hx) / d * (d < 180 ? d : 180); y = statue ? statue->y : hy + (foe.y - hy) / d * (d < 180 ? d : 180);
    }
    for (u = 0; (u = next(u, OWN, INFANTRY)) != 0;) {
        if (!soldier(u) || sent(u) || distance(u, hx, hy) > CALLED) continue;
        if (p[STATE] == 0 && foe.found < FEW) { if (note(u)->v[0]) { note(u)->v[0] = 0; release(u); } continue; }
        total += weight(u);
        if (distance(u, x, y) < LINE) close += weight(u);
    }
    if (foe.found < FEW || total == 0) return;
    float strength = odds(x, y, foe.x, foe.y);
    int age = (frame() - p[SINCE]) / 5, was = p[STATE], near_line = gap(foe.x, foe.y, x, y) < MEET;
    if (p[STATE] == 0) p[STATE] = strength > 1.5f ? STRIKING : GATHERING;
    else if (p[STATE] == GATHERING && (close * 10 >= total * 7 || age > 15 || near_line)) p[STATE] = STRIKING;
    else if (p[STATE] == STRIKING && age > 15 && strength < 0.5f && !near_line) p[STATE] = GATHERING;
    if (p[STATE] != was) { p[SINCE] = frame(); say(p[STATE] == STRIKING ? "home_strikes" : "home_gathers", nearest(x, y, CALLED, OWN, INFANTRY), total * 1000 + close, strength > 99 ? 9999 : whole(strength * 100)); }
    for (u = 0; (u = next(u, OWN, INFANTRY)) != 0;) {
        if (!soldier(u) || sent(u) || distance(u, hx, hy) > CALLED || !claim(u, 3)) continue;
        note(u)->v[0] = 1;
        if (p[STATE] == STRIKING) { if (u->fighting * 3 < u->men || p[SINCE] == frame()) attack_move(u, foe.x, foe.y); }
        else if (distance(u, x, y) > LINE - 80) { if (!u->fighting) move(u, x, y); }
        else guard(u, x, y);
    }
}

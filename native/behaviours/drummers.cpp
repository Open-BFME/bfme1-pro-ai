// Drummer Trolls walk behind the trolls, beside each other, because each leads the other as well. They never fight: a drummer
// that attacks gives no leadership (AllowPowerWhenAttacking = No). The drum makes trolls near it run faster for ten seconds, once
// in five minutes, so it is kept for the last stretch to the enemy, a chase, or an escape, and the trolls run while it lasts.
// A drummer belongs to the biggest group of trolls, wherever it is; without two trolls together he leads foot soldiers.
static LedGroup trolls_for(Unit *d) {
    LedGroup g = {0, 0, 0, 0, 0};
    float most = 0, hx, hy;
    int n = 0, home = base_of(me(), &hx, &hy);
    Unit *t, *o;
    for (t = 0; (t = next(t, OWN, TROLL)) != 0;) {
        int around = 0;
        if (named(t, "Drummer")) continue;
        for (o = 0; (o = next(o, OWN, TROLL)) != 0;) around += !named(o, "Drummer") && distance(o, t) < 300;
        float worth = around / (1 + distance(d, t) / 3000) * (t->id == note(d)->v[0] ? 1.4f : 1.0f) * (home && distance(t, hx, hy) > 900 ? 1.6f : 1.0f);
        if (around > 1 && worth > most) { most = worth; g.centre = t; }
    }
    if (g.centre == 0) return g;
    for (o = 0; (o = next(o, OWN, TROLL)) != 0;) if (!named(o, "Drummer") && distance(o, g.centre) < 300) { g.x += o->x; g.y += o->y; ++n; }
    g.x /= n; g.y /= n;
    if (note(d)->v[0] != g.centre->id) { note(d)->v[0] = g.centre->id; say("leads_trolls", d, g.centre->id, n); }
    return g;
}
static void drummers() {
    static const char ROAR[] = "Command_SpecialAbilityRoar";
    enum { RUN = 9 * 5, FORWARD = 1, AWAY };
    PlayerNote *p = player_note();                           // v[0] until when the trolls run, v[1] which way, v[2] the drummer, v[3] the enemy
    const Leadership *l = 0;
    int count = 0;
    Unit *d, *t, *e;
    for (d = 0; (d = next(d, OWN, TROLL)) != 0;) {
        if (!named(d, "Drummer")) continue;
        l = leadership_of(d);
        LedGroup g = trolls_for(d);
        if (g.centre == 0) g = group_for(d, l, 1);
        if (!claim(d, 3) || d->order == USING_ABILITY) continue;
        float x, y;
        if (g.centre && distance(d, g.x, g.y) > 450) {       // still far behind: straight there, with a new order only when they have moved on
            int *at = &note(d)->v[2];
            if (gap(packed_x(*at), packed_y(*at), g.x, g.y) > 200) *at = pack(g.x, g.y);
            hold(d, packed_x(*at), packed_y(*at));
        } else if (g.centre) take_place(d, g, nearest(d->x, d->y, 120, ENEMY, TROOPS | HERO) ? 220.0f : 100.0f, count == 0 ? -45.0f : count == 1 ? 45.0f : 0);   // farther back when they come for him
        else if (base_of(me(), &x, &y) && distance(d, x, y) > 300) hold(d, x, y);
        ++count;
        if (frame() < p->v[0] + 25 || ability(d, ROAR) != READY) continue;
        int trolls = 0, touching = 0;
        float first = 1000;
        Unit *foe = 0;
        for (t = 0; (t = next(t, OWN, TROLL)) != 0;) {
            if (named(t, "Drummer") || distance(t, d) > 180) continue;
            ++trolls;
            e = nearest(t->x, t->y, 450, ENEMY, ARMY);
            if (e && distance(t, e) < first) { first = distance(t, e); foe = e; }
            touching += e && distance(t, e) < 60;
        }
        if (trolls < 3 || foe == 0) continue;
        int lost = hit_points(d->x, d->y, 400, ENEMY) > 2 * hit_points(d->x, d->y, 400, FRIEND);
        if (!lost && (touching || first < 140)) continue;
        if (!use(d, ROAR)) continue;
        p->v[0] = frame() + RUN; p->v[1] = lost ? AWAY : FORWARD; p->v[2] = d->id; p->v[3] = foe->id;
        say(lost ? "roar_away" : "roar_forward", d, trolls, whole(first));
    }
    if (frame() >= p->v[0]) return;
    d = unit(p->v[2]); e = unit(p->v[3]);
    float x, y;
    for (t = 0; (t = next(t, OWN, TROLL)) != 0;) {
        if (named(t, "Drummer") || d == 0 || distance(t, d) > 350) continue;
        if (p->v[1] == AWAY) { if (base_of(me(), &x, &y) && claim(t, 2)) move(t, x, y); }
        else if (e == 0 || t->fighting) release(t);
        else if (claim(t, 2)) attack(t, e);
    }
}

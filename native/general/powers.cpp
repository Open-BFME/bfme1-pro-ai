// What to learn and where to cast. One rule for each kind of effect; which power has which is data.
enum { FIELD_RULE = 650, FORMATION = 170 };                  // nothing is called or planted within 650 of a base, outpost or expansion; whoever is called stands about up to FORMATION from the spot
static int in_the_field(float x, float y, float clear) {
    float bx, by;
    const char *name;
    for (int i = 0; (name = site(i, &bx, &by)) != 0; ++i) if ((site_kind(name) == POST_SITE || site_kind(name) == BASE_SITE) && gap(x, y, bx, by) < clear) return 0;
    return 1;
}
static void cast_one(General *g, const Faction *f, const Power *p) {
    enum { FIGHT_AT = 350 };
    Unit *u, *best = 0;
    float most = (float)p->least, x = 0, y = 0;
    if (p->effect == LASTING || power(p->name) != READY) return;
    switch (p->effect) {
    case MEND_MEN: case HELP_MEN:
        for (u = 0; (u = next(u, OWN, BATTALION)) != 0;) {
            float worth_ = 0;
            if (!u->fighting) continue;
            for (Unit *o = 0; (o = next(o, OWN, BATTALION | HERO)) != 0;) if (distance(o, u) < p->radius) worth_ += p->effect == HELP_MEN ? (float)gold_of(o) : gold_of(o) / (fitness(o) + 0.05f) * (1 - fitness(o));
            if (worth_ > most) { most = worth_; best = u; }
        }
        if (best && cast(p->name, best->x, best->y)) why(p->name, "our men fight there: gold helped", whole(most), whole(best->x), whole(best->y), 0);
        return;
    case RAISE: {
        int raw = 0;
        for (u = 0; (u = next(u, OWN, BATTALION)) != 0;) if (same_text(u->name, p->whom) && !has_upgrade(u, p->gives)) { ++raw; best = u; }
        if (raw >= p->least && cast(p->name, best->x, best->y)) why(p->name, "new men: battalions", raw, 0, 0, 0);
        return;
    }
    case WHOLE_ARMY: {
        float all = 0;
        for (u = 0; (u = next(u, OWN, BATTALION | MONSTER)) != 0;) if (u->fighting) { all += gold_of(u); best = u; }
        if (all > most && cast(p->name, best->x, best->y)) why(p->name, "gold of ours that fights", whole(all), 0, 0, 0);
        return;
    }
    case HELP_HOUSES:
        for (u = 0; (u = next(u, OWN, BUILDING)) != 0;) if (is_one_of(u->name, f->farms) && finished(u)) {
            float n = 1;
            for (Unit *o = 0; (o = next(o, OWN, BUILDING)) != 0;) n += is_one_of(o->name, f->farms) && distance(o, u) < p->radius;
            if (n > most) { most = n; best = u; }
        }
        if (best && cast(p->name, best->x, best->y)) why(p->name, "farms reached", whole(most) - 1, whole(best->x), whole(best->y), 0);
        return;
    case SPY: {                                              // the base or outpost of his that we have not seen for longest
        int oldest = frame() - 300;
        const char *name;
        float sx, sy;
        for (int i = 0; i < MOST_SITES && (name = site(i, &sx, &sy)) != 0; ++i) if (site_kind(name) >= POST_SITE && to_nearest_base(sx, sy, 1) < to_nearest_base(sx, sy, 0) && g->looked[i] < oldest) { oldest = g->looked[i]; x = sx; y = sy; most = 1; }
        if (most >= 1 && cast(p->name, x, y, 1)) why(p->name, "not seen for longest: since frame", oldest, whole(x), whole(y), 0);
        return;
    }
    case GROVE: case CALL:
        for (u = 0; (u = next(u, ENEMY, ARMY)) != 0;) {
            if (u->inside || !in_the_field(u->x, u->y, p->effect == CALL ? (float)FIELD_RULE + FORMATION : (float)FIELD_RULE) || !gold_about(u->x, u->y, FIGHT_AT, OWN, 1)) continue;
            float worth_ = (float)gold_about(u->x, u->y, p->radius + 100, ENEMY, 0);
            if (worth_ > most) { most = worth_; best = u; }
        }
        if (best && cast(p->name, best->x, best->y)) why(p->name, "a fight in the field: his gold there, ours", whole(most), gold_about(best->x, best->y, FIGHT_AT, OWN, 0), whole(best->x), whole(best->y));
    }
}
static void powers(General *g, const Faction *f) {
    if (g->science < f->power_count && learn(f->powers[g->science].science)) ++g->science;
    for (int i = 0; i < g->science; ++i) cast_one(g, f, &f->powers[i]);
}

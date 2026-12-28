// Which battalion comes next: the strategy's shares, bent towards what does well against the enemies we have seen, never below the floors.
static const float SWING = 1.5f;                              // what was scouted changes a share by half at most: the tables know nothing of upgrades, joined battalions and room to stand
static float advantage(const General *g, int sort) {         // of the same gold in this sort, against what we know of him: 1 is even
    float sum = 0, all = 0;
    for (int i = 0; i < g->seen_count; ++i) if (g->seen[i].sort >= 0) {
        float w = g->seen[i].gold * gone_by(g->seen[i].at);
        sum += w * match_table.match[sort][g->seen[i].sort]; all += w;
    }
    if (all < 1) return 1;
    float x = sum / all / 16;                                // steps of two
    x = x > 0 ? 1 + x / 2 : 1 / (1 - x / 2);
    return x > SWING ? SWING : x < 1 / SWING ? 1 / SWING : x;
}
static float fit_of(const General *g, const Faction *f, const Strategy *s) {   // how a strategy's army would do against what we know
    float sum = 0, all = 0;
    for (int i = 0; i < f->breed_count; ++i) if (s->shares[i]) { sum += s->shares[i] * advantage(g, sort_named(f->breeds[i].name)); all += s->shares[i]; }
    return sum / all;
}
static int crowded() { return command_points() * 10 > command_point_limit() * 7; }   // soon no more men are allowed: from here on the dearer ones, for they are worth more in the same room
static void wanted_shares(const General *g, const Faction *f, const Strategy *s, float *share) {
    static const int GROUPS[] = {R_LINE | R_SPEAR, R_SHOOT, R_RIDE};
    const int *floors = s->floors ? s->floors : f->floors;
    int i, k;
    float all = 0;
    for (i = 0; i < f->breed_count; ++i) { share[i] = s->shares[i] ? s->shares[i] * advantage(g, sort_named(f->breeds[i].name)) : 0; all += share[i]; }
    if (crowded()) for (all = 0, i = 0; i < f->breed_count; ++i) { share[i] *= match_table.cost[sort_named(f->breeds[i].name)]; all += share[i]; }
    for (i = 0; i < f->breed_count; ++i) share[i] *= 100 / all;
    for (k = 0; k < 3; ++k) {
        float sum = 0;
        for (i = 0; i < f->breed_count; ++i) if (f->breeds[i].role & GROUPS[k]) sum += share[i];
        if (sum <= 0 || sum >= floors[k]) continue;
        for (i = 0; i < f->breed_count; ++i) share[i] = f->breeds[i].role & GROUPS[k] ? share[i] * floors[k] / sum : share[i] * (100 - floors[k]) / (100 - sum);
    }
}
static int count_breed(const Faction *f, int breed) {        // battalions, standing or joined; those in the making come on top
    int a, b, n = 0;
    for (Unit *u = 0; (u = next(u, OWN, ARMY)) != 0;) if (!(u->kind & SUMMONED) && breeds_in(f, u, &a, &b)) n += (a == breed) + (b == breed);
    return n;
}
// The breeds in the order in which they are missed most; how many of them have less than their share
static int most_missed(const General *g, const Faction *f, const Strategy *s, const int *have, int *order) {
    float share[MOST_BREEDS], gap_[MOST_BREEDS], total = 800;    // the next battalion counts too
    int i, k;
    wanted_shares(g, f, s, share);
    for (i = 0; i < f->breed_count; ++i) if (share[i] > 0) total += have[i] * (float)match_table.cost[sort_named(f->breeds[i].name)];
    for (i = 0; i < f->breed_count; ++i) { gap_[i] = share[i] > 0 ? share[i] / 100 * total - have[i] * (float)match_table.cost[sort_named(f->breeds[i].name)] : -1e9f; order[i] = i; }
    for (i = 0; i < f->breed_count; ++i) for (k = i + 1; k < f->breed_count; ++k) if (gap_[order[k]] > gap_[order[i]]) { int t = order[i]; order[i] = order[k]; order[k] = t; }
    for (k = 0; k < f->breed_count && gap_[order[k]] > 0;) ++k;
    return k;
}

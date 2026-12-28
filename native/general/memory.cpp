// What we know of the enemy: his men with the place and time of the last look, and his houses until we see the bare ground.
enum { FADES = 600, FORGOTTEN = 1200, JUST_NOW = 50 };       // a man counts in full for a minute at the place where he was, less and less for two more
static float gone_by(int at) { int age = frame() - at; return age < FADES ? 1.0f : age > FORGOTTEN ? 0 : (float)(FORGOTTEN - age) / (FORGOTTEN - FADES); }

static void remember_men(General *g) {
    int i, n = 0;
    for (i = 0; i < g->seen_count; ++i) {
        Seen s = g->seen[i];
        if (frame() - s.at >= FORGOTTEN || unit(s.id)) continue;
        // Not where he was, though we look: dead or moved on. He counts for the army we expect, not for the danger of the place
        if (s.x >= 0 && visible(s.x, s.y)) { if (frame() - s.at < 15) continue; s.x = s.y = -1; }   // vanished before our eyes: dead
        g->seen[n++] = s;
    }
    for (Unit *u = 0; (u = next(u, ENEMY, ARMY)) != 0 && n < MOST_SEEN;) {
        if (u->inside || u->kind & SUMMONED) continue;
        Seen *s = &g->seen[n++];
        int j = joined_named(u->name);
        s->id = u->id; s->kind = u->kind; s->gold = gold_of(u); s->at = frame(); s->x = u->x; s->y = u->y;
        s->sort = j >= 0 ? JOINED[j].a : sort_named(u->name);
        if (j < 0 || n == MOST_SEEN) continue;               // of a joined battalion both halves count
        g->seen[n] = *s; g->seen[n].sort = JOINED[j].b; g->seen[n].gold /= 2; s->gold -= g->seen[n].gold; ++n;
    }
    g->seen_count = n;
}
static int stands(const Unit *b) { return worth_razing(b) && !named(b, "Wall") && !named(b, "Bridge") && !named(b, "Gate") && !named(b, "Upgrade") && !named(b, "Elevator"); }
static int farm_house(const Unit *b) { for (int i = 0; EARNS[i]; ++i) if (named(b, EARNS[i])) return 1; return 0; }
static void remember_houses(General *g) {
    int i, n = 0;
    for (i = 0; i < g->house_count; ++i) {
        House h = g->houses[i];
        if (unit(h.id)) continue;
        if (visible(h.x, h.y)) { say("house_gone", 0, whole(h.x), whole(h.y)); continue; }
        g->houses[n++] = h;
    }
    for (Unit *b = 0; (b = next(b, ENEMY, BUILDING)) != 0 && n < MOST_HOUSES;) {
        if (!stands(b) || b->player == me()) continue;
        House *h = &g->houses[n++];
        h->id = b->id; h->kind = b->kind; h->at = frame(); h->x = b->x; h->y = b->y;
        h->flags = (makes_troops(b) ? H_TRAINS : 0) | (named(b, "Keep") ? H_KEEP : 0) | (b->range > 0 || named(b, "Tower") ? H_TOWER : 0) | (farm_house(b) ? H_FARM : 0);
    }
    g->house_count = n;
}
static int houses_at(const General *g, float x, float y, float radius, int flags) {   // flags 0: any
    int n = 0;
    for (int i = 0; i < g->house_count; ++i) n += gap(g->houses[i].x, g->houses[i].y, x, y) < radius && (flags == 0 || g->houses[i].flags & flags);
    return n;
}
// Gold of enemies known to be about a place; a tower is worth a battalion of archers
static int danger(const General *g, float x, float y, float radius) {
    enum { A_TOWER = 250 };
    float gold = 0;
    for (int i = 0; i < g->seen_count; ++i) if (g->seen[i].x >= 0 && gap(g->seen[i].x, g->seen[i].y, x, y) < radius) gold += g->seen[i].gold * gone_by(g->seen[i].at);
    return whole(gold) + A_TOWER * houses_at(g, x, y, radius, H_TOWER);
}
static int his_army(const General *g) {                      // all we have seen of him lately, wherever it is
    float gold = 0;
    for (int i = 0; i < g->seen_count; ++i) if (!(g->seen[i].kind & SIEGE)) gold += g->seen[i].gold * gone_by(g->seen[i].at);
    return whole(gold);
}
static int gold_about(float x, float y, float radius, int sides, int fighting) {
    int gold = 0;
    for (Unit *u = 0; (u = next(u, sides, ARMY)) != 0;) if (!u->inside && distance(u, x, y) < radius && (!fighting || u->fighting)) gold += gold_of(u);
    return gold;
}

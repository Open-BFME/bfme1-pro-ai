// Which place each squad goes to. Places are the flags of the map and the houses we have seen; each is judged by what it is worth, what we
// know to stand there and how far it is. In this order: defend, take free land, raid his farms, push with everybody else.
static void look_about(General *g) {
    float x, y;
    const char *name;
    for (int i = 0; i < MOST_SITES && (name = site(i, &x, &y)) != 0; ++i) {
        if (!visible(x, y)) continue;
        g->looked[i] = frame();
        if (!contains(name, "Lair") || g->cleared[i]) continue;
        int stands_ = 0;
        for (Unit *b = 0; (b = next(b, ANYONE, BUILDING)) != 0;) stands_ |= named(b, "Lair") && distance(b, x, y) < 60;
        if (!stands_) { g->cleared[i] = 1; say("lair_gone", 0, whole(x), whole(y)); }
    }
}
static float to_nearest_base(float x, float y, int enemies) {   // his bases or ours and our allies'; ours also while its keep is down
    float least_ = enemies ? 1e9f : gap(x, y, mine()->home_x, mine()->home_y), bx, by;
    for (int p = 0; p < MOST_PLAYERS; ++p) if (base_of(p, &bx, &by) && is_enemy_player(p) == enemies && gap(x, y, bx, by) < least_) least_ = gap(x, y, bx, by);
    return least_;
}
static Unit *house_on(float x, float y, int kind) {          // who has built on this flag, as far as we see
    if (kind == FARM_SITE) return farm_on(x, y);
    for (Unit *b = 0; (b = next(b, ANYONE, BUILDING)) != 0;) if (distance(b, x, y) < 260 && !named(b, "Lair")) return b;
    return 0;
}
static int squad_goes_to(const General *g, int not_me, float x, float y) {
    for (int q = 1; q < SQUADS; ++q) if (q != not_me && g->squads[q].goal && gap(g->squads[q].x, g->squads[q].y, x, y) < 60) return 1;
    return 0;
}
static int members(int q) { int n = 0; for (Unit *u = 0; (u = next(u, OWN, ARMY)) != 0;) n += note(u)->v[N_SQUAD] == q; return n; }
static int kind_at(float x, float y) {                       // of the flag at this place
    float sx, sy;
    const char *name;
    for (int i = 0; (name = site(i, &sx, &sy)) != 0; ++i) if (site_kind(name) && gap(x, y, sx, sy) < 10) return site_kind(name);
    return NO_SITE;
}
static void set_goal(int q, Squad *s, int goal, float x, float y, const char *because, int a, int b) {
    static const char *const NAMES[] = {"no_goal", "gathers", "defends", "pushes", "raids", "takes"};
    if (s->goal != goal || (goal != G_DEFEND && gap(s->x, s->y, x, y) > 150)) { s->goal_since = frame(); s->since = 0; s->house = 0; why(NAMES[goal], because, whole(x), whole(y), a, b * 10 + q); }
    if (gap(s->x, s->y, x, y) > 100) s->detour = 0;
    s->goal = goal; s->x = x; s->y = y;
    s->kind = kind_at(x, y);
}

// ---- One battalion on an errand: land to take, a farm to burn
static int find_land(const General *g, const Unit *u, int q, float *gx, float *gy) {
    enum { GUARDS = 250, EARLY = 1800 };
    float x, y, least_ = 1e9f;
    const char *name;
    for (int i = 0; i < MOST_SITES && (name = site(i, &x, &y)) != 0; ++i) {
        int kind = site_kind(name);
        if ((kind != FARM_SITE && kind != POST_SITE) || frame() < g->barred[i]) continue;
        float ours = to_nearest_base(x, y, 0), his = to_nearest_base(x, y, 1);
        if (his < ours * (frame() < EARLY ? 1.0f : 0.6f) || squad_goes_to(g, q, x, y) || danger(g, x, y, 350) > GUARDS || lair_at(x, y, 300)) continue;
        Unit *b = house_on(x, y, kind);
        if ((b && b->side != ENEMY) || houses_at(g, x, y, 260, 0)) continue;
        if (kind == POST_SITE && frame() < EARLY) continue;  // it costs as much as a hall
        float d = distance(u, x, y) + 0.5f * ours + (kind == POST_SITE ? 400 : 0);
        if (d < least_ && way_to_foot(u, x, y)) { least_ = d; *gx = x; *gy = y; }
    }
    return least_ < 1e9f;
}
static int find_farm_to_burn(const General *g, const Unit *u, int q, int mine_, float *gx, float *gy) {   // mine_: gold of all who go
    enum { UNSEEN = 600 };
    float x, y, least_ = 1e9f;
    const char *name;
    for (int i = 0; i < MOST_SITES && (name = site(i, &x, &y)) != 0; ++i) {
        if (site_kind(name) != FARM_SITE || frame() < g->barred[i] || squad_goes_to(g, q, x, y) || danger(g, x, y, 500) * 100 > mine_ * RAID_DANGER) continue;
        int stands_ = houses_at(g, x, y, 200, H_FARM), his_side = to_nearest_base(x, y, 1) < to_nearest_base(x, y, 0);
        if (!stands_ && (!his_side || (g->looked[i] && frame() - g->looked[i] < UNSEEN))) continue;      // bare when we last looked
        float d = distance(u, x, y) - (stands_ ? 600 : 0) + (lair_at(x, y, 300) ? 800 : 0);
        if (d < least_ && way_to_foot(u, x, y)) { least_ = d; *gx = x; *gy = y; }
    }
    return least_ < 1e9f;
}
static void to_army(Unit *u, const char *because) { say(because, u, note(u)->v[N_SQUAD], whole(100 * fitness(u))); note(u)->v[N_SQUAD] = 0; }
static int send_errand(General *g, const Unit *u, int q, int gold) {   // the next place for a party, chosen from where one of them stands
    float x, y;
    int raid = q <= RAID_C;
    if (!(raid ? find_farm_to_burn(g, u, q, gold, &x, &y) : find_land(g, u, q, &x, &y))) return 0;
    set_goal(q, &g->squads[q], raid ? G_RAID : G_TAKE, x, y, raid ? "his farm: danger, our gold" : "free land: danger, our gold", danger(g, x, y, 400), gold);
    return 1;
}
static void bar(General *g, float at_x, float at_y, int frames) {      // no party goes there for so long
    float x, y;
    const char *name;
    for (int i = 0; i < MOST_SITES && (name = site(i, &x, &y)) != 0; ++i) if (gap(x, y, at_x, at_y) < 10) g->barred[i] = frame() + frames;
}
static void run_errand(General *g, int q) {
    enum { THERE = 45, PATIENCE = 500, NEAR = 300, AFTER_A_SCARE = 200 };
    static const float TIRED = 0.5f;
    Squad *s = &g->squads[q];
    Unit *u, *b;
    int raids_ = q <= RAID_C, n = 0, gold = 0;
    for (u = 0; (u = next(u, OWN, ARMY)) != 0;) if (note(u)->v[N_SQUAD] == q) {
        ++n; gold += gold_of(u);
        if (u->inside || note(u)->v[N_STATE] == U_HURT || note(u)->v[N_STATE] == U_LEFT) continue;
        Spot foe = foes_near(u->x, u->y, NEAR);
        float strength = foe.found >= 3 ? odds(u->x, u->y, foe.x, foe.y) : 100;
        if (strength < 0.7f || (fitness(u) < 0.4f && foe.found)) {      // away from here, and if he is not much hurt to another place: somebody is always over there
            bar(g, s->x, s->y, AFTER_A_SCARE);
            s->goal = NO_GOAL;
            if (fitness(u) < TIRED || q >= TAKE_A) { to_army(u, "breaks_off"); s->rest = frame() + 50; }
            if (claim(u, 3)) walk(u, g->home_x, g->home_y);
            continue;
        }
        if (!claim(u, 3)) continue;
        b = house_on(s->x, s->y, s->kind);
        if (foe.found && strength > 1.2f && u->kind & BATTALION && gap(u->x, u->y, foe.x, foe.y) < 200) { if (!u->fighting) attack_move(u, foe.x, foe.y); continue; }
        if (b && b->side == ENEMY && distance(u, b) < 500) { attack(u, b); s->goal_since = frame(); continue; }
        if (distance(u, s->x, s->y) > THERE) { Spot via = next_point(s, u, u->x, u->y); walk(u, via.x, via.y); }
    }
    if (!n) { s->goal = NO_GOAL; return; }
    b = house_on(s->x, s->y, s->kind);
    int done = s->goal == NO_GOAL || (b && b->side != ENEMY) || (raids_ && visible(s->x, s->y) && !b && men_near(s->x, s->y, THERE * 2, OWN, ARMY) && frame() - s->goal_since > 60);
    if (!done && frame() - s->goal_since < PATIENCE + (s->goal == G_TAKE ? 300 : 0)) return;
    if (!done) {                                             // half a minute more than the way takes, and nothing: somebody or something prevents it
        enum { BARRED = 1500 };
        bar(g, s->x, s->y, BARRED);
        why("gives_up_a_place", raids_ ? "to raid" : "to take", whole(s->x), whole(s->y), q, 0);
    }
    s->goal = NO_GOAL;
    for (u = 0; (u = next(u, OWN, ARMY)) != 0;) if (note(u)->v[N_SQUAD] == q) {
        if (s->goal == NO_GOAL && !send_errand(g, u, q, gold)) to_army(u, "errands_done");
    }
}
// Who goes: the scout for land, riders for farms; in the first minutes there is only foot
static Unit *fit_for(const General *g, const Faction *f, int raid, const Unit *mate = 0) {   // mate: somebody to go with this one
    Unit *best = 0;
    float least_ = 1e9f;
    for (Unit *u = 0; (u = next(u, OWN, ARMY)) != 0;) {
        int q = note(u)->v[N_SQUAD], scout = f->scout && same_text(u->name, f->scout), role = role_of(f, u);
        if (u->inside || u->fighting || note(u)->v[N_STATE] || q > ARMY_B || (q && g->squads[q].goal != G_GATHER)) continue;
        if (scout ? raid : !fights(u) || !(u->kind & BATTALION) || fitness(u) < 0.7f) continue;
        if (raid ? role & R_SHOOT : role & R_RIDE) continue;     // riders burn, foot takes
        float cost = scout ? 0 : raid && !(role & R_RIDE) ? (role & R_SPEAR ? 1500.0f : 1000.0f) + gold_of(u) : (float)gold_of(u);
        if (mate) { cost = distance(u, mate) + (role & R_RIDE ? 0 : 300); if (cost > 900) continue; }
        if (cost < least_) { least_ = cost; best = u; }
    }
    return best;
}
static void send_errands(General *g, const Faction *f, int total) {
    // Six lost farms of ten fall to a single battalion, in half a minute, and somebody is at his farms most of the time: so single
    // riders to several farms at once, from the first minute on. least_: battalions we must have for it
    static const int ORDER[] = {TAKE_A, RAID_A, TAKE_B, RAID_B, TAKE_C, RAID_C}, LEAST[] = {0, 1, 0, 3, 5, 6};
    enum { WEAK = 300 };
    for (int k = 0; k < 6; ++k) {
        int q = ORDER[k], raid = q <= RAID_C, least_ = LEAST[k];
        if (members(q) || total < least_ || frame() < g->squads[q].rest) continue;
        Unit *u = fit_for(g, f, raid), *mate = 0;
        g->squads[q].rest = frame() + 25;
        if (!u) continue;
        int from = note(u)->v[N_SQUAD];
        note(u)->v[N_SQUAD] = q;
        if (raid && gold_of(u) < WEAK) mate =     /* the first Soldiers go in pairs */ fit_for(g, f, raid, u);
        if (!send_errand(g, u, q, gold_of(u) + (mate ? gold_of(mate) : 0))) { note(u)->v[N_SQUAD] = from; continue; }
        if (mate) note(mate)->v[N_SQUAD] = q;
        say(raid ? "goes_raiding" : "goes_to_take", u, mate ? mate->id : 0, q);
    }
}

// ---- The armies
struct Target { float x, y, score; int need, gold; };        // gold: what we have for it
static void weigh(Target *best, float x, float y, float worth_, int need, float from_x, float from_y) {
    enum { BEYOND_US = 3000 };                               // what is too strong for it comes last
    if (shunned(x, y)) return;
    float score = worth_ - gap(from_x, from_y, x, y) / 6 - need * 0.25f - (need * 10 > best->gold * 9 ? BEYOND_US : 0);
    if (score > best->score) { best->x = x; best->y = y; best->score = score; best->need = need; }
}
// What gets us into a shut castle: engines, those whose blows open a gate, and two for whoever throws stones
static int openers() {
    const Faction *f = &FACTIONS[mine()->faction - 1];
    int n = 0;
    for (Unit *u = 0; (u = next(u, OWN, TROOPS | HERO | SIEGE)) != 0;) n += u->kind & SIEGE ? siege_engine(u) : throws_stones(u) ? 2 * (u->health > SOUND) : breaks_gates(f, u);
    return n;
}
static int can_open() {                                      // two, or one when no second one is allowed; and more than stood there in vain
    int n = openers();
    return (n > mine()->held || frame() >= mine()->held_until) && (n >= 2 || (n == 1 && command_points() * 10 > command_point_limit() * 9));
}
static int push_target(General *g, int q, float from_x, float from_y, Target *t) {   // 0: nothing is worth it now
    enum { FOR_POSTS = 1800 };
    float x, y;
    const char *name;
    int i, shut_out = 0, bases = 0, army_ = his_army(g), breaches = can_open();
    Unit *any = nearest(from_x, from_y, TOGETHER, OWN, INFANTRY | CAVALRY);
    t->score = -1e9f; t->need = 0;
    if (!any) return 0;
    for (i = 0; i < MOST_PLAYERS; ++i) if (is_enemy_player(i) && base_of(i, &x, &y)) {
        int d = danger(g, x, y, 1100), half = army_ * PUSH_ODDS / 100, shut = is_shut(i);
        ++bases;
        if (shut && !breaches) { ++shut_out; continue; }
        weigh(t, x, y, shut ? 1300.0f : 1000.0f, d > half ? d : half, from_x, from_y);      // the engines cannot do it without the army
    }
    // No base of his is left, but he lives while one house stands, and builds it up again: the nearest we know of, and the land that has waited for us can wait
    if (!bases) for (i = 0; i < g->house_count; ++i) if (way_to_foot(any, g->houses[i].x, g->houses[i].y)) weigh(t, g->houses[i].x, g->houses[i].y, 1500, danger(g, g->houses[i].x, g->houses[i].y, 500), from_x, from_y);
    if (!bases && t->score > -1e9f) return 1;
    for (i = 0; (name = site(i, &x, &y)) != 0; ++i) {
        int kind = site_kind(name);
        if (squad_goes_to(g, q, x, y) || (kind && !way_to_foot(any, x, y))) continue;     // a field inside his walls falls with the castle
        if (kind == FARM_SITE && houses_at(g, x, y, 200, H_FARM)) weigh(t, x, y, 700, danger(g, x, y, 500), from_x, from_y);     // what the raiders are too weak for
        if (kind == FARM_SITE && lair_at(x, y, 300) && to_nearest_base(x, y, 1) > to_nearest_base(x, y, 0) && !houses_at(g, x, y, 200, 0)) weigh(t, x, y, 700, 350 + danger(g, x, y, 500), from_x, from_y);     // land of ours that beasts keep: they are too many for the one who takes it
        if (kind != POST_SITE && kind != BASE_SITE) continue;
        float bx, by;
        int alive = 0, bare = houses_at(g, x, y, 500, 0) == 0;
        for (int p = 0; p < MOST_PLAYERS; ++p) alive |= base_of(p, &bx, &by) && gap(x, y, bx, by) < 400;       // weighed above, or a friend's
        if (alive) continue;
        if (bare) {                                          // nobody's yet: plots for farms, once the first halls stand
            if (kind == POST_SITE && frame() > FOR_POSTS && !(house_on(x, y, kind) && house_on(x, y, kind)->side != ENEMY) && to_nearest_base(x, y, 1) * 1.5f > to_nearest_base(x, y, 0)) weigh(t, x, y, 600, 400 + danger(g, x, y, 500), from_x, from_y);
            continue;
        }
        weigh(t, x, y, 950, danger(g, x, y, 700), from_x, from_y);
    }
    if (t->score > -1e9f || shut_out) return t->score > -1e9f;
    int oldest = 1 << 30;
    for (i = 0; i < MOST_SITES && (name = site(i, &x, &y)) != 0; ++i) if (site_kind(name) && g->looked[i] < oldest && !shunned(x, y)) { oldest = g->looked[i]; t->x = x; t->y = y; }
    return oldest < 1 << 30;
}
static int threat_at_home(const General *g, float *x, float *y) {   // gold of the enemies we see at our base, or at an ally's near us
    enum { FAR = 3000, ROUND = 1000 };
    int most = 0;
    for (int p = 0; p < MOST_PLAYERS; ++p) {
        float bx = g->home_x, by = g->home_y;                // ours also while the keep is down
        if (p != me() && (!base_of(p, &bx, &by) || is_enemy_player(p) || gap(bx, by, g->home_x, g->home_y) > FAR)) continue;
        int gold = 0;
        Unit *first = 0;
        for (Unit *e = 0; (e = next(e, ENEMY, ARMY)) != 0;) if (!e->inside && !(e->kind & FLYER) && distance(e, bx, by) < ROUND) { int w = gold_of(e); gold += w; if (w && (!first || distance(e, bx, by) < distance(first, bx, by))) first = e; }
        if (first && gold > most) { most = gold; *x = first->x; *y = first->y; }
    }
    return most;
}
static int house_known(int id, float *x, float *y) {        // the engines' target, while nobody looks at it
    const General *g = mine();
    for (int i = 0; i < g->house_count; ++i) if (g->houses[i].id == id) { *x = g->houses[i].x; *y = g->houses[i].y; return 1; }
    return 0;
}
static int push_place(float *x, float *y) {                  // for the engines: with the first army when it goes for a base or an outpost
    const Squad *s = &mine()->squads[ARMY_A];
    if (s->goal != G_PUSH || s->kind == FARM_SITE) return 0;
    *x = s->x; *y = s->y;
    return 1;
}
// For the specialists who go with an army without belonging to it: its weight and place while it is on a push; and whether it falls back there
static int army_out(float *x, float *y) {
    const Squad *best = 0;
    for (int q = ARMY_A; q <= ARMY_B; ++q) { const Squad *s = &mine()->squads[q]; if (s->goal == G_PUSH && s->weight && (!best || s->weight > best->weight)) best = s; }
    if (!best) return 0;
    *x = best->cx; *y = best->cy;
    return best->weight;
}
static int army_falls_back(float x, float y) {
    for (int q = ARMY_A; q <= ARMY_B; ++q) { const Squad *s = &mine()->squads[q]; if (s->weight && s->mode == M_BACK && gap(s->cx, s->cy, x, y) < 700) return 1; }
    return 0;
}
// The middle of a crowd that stands before our base: the engines shoot at it from inside
static int besieged(float *x, float *y) {
    enum { CROWD = 600, ROUND = 1300 };
    const General *g = mine();
    float sx = 0, sy = 0;
    int gold = 0;
    if (g->faction <= 0) return 0;
    for (Unit *e = 0; (e = next(e, ENEMY, ARMY)) != 0;) if (!e->inside && distance(e, g->home_x, g->home_y) < ROUND) { int w = gold_of(e); gold += w; sx += e->x * w; sy += e->y * w; }
    if (gold < CROWD) return 0;
    *x = sx / gold; *y = sy / gold;
    return 1;
}
// A crowd before our own base: every engine shoots at the thickest part of it within range, from as far inside as it can
static int shoot_from_home() {
    float x, y, hx, hy;
    if (!base_of(me(), &hx, &hy) || !besieged(&x, &y)) return 0;
    for (Unit *u = 0; (u = next(u, OWN, SIEGE)) != 0;) {
        if (!siege_engine(u) || u->inside || distance(u, hx, hy) > 1200 || !claim(u, 3)) continue;
        Unit *best = unit(u->target);
        int most = 5;
        if (!best || distance(u, best) > SIEGE_REACH || distance(u, best) < SIEGE_TOO_NEAR) for (Unit *e = best = 0; (e = next(e, ENEMY, ARMY)) != 0;) {
            float d = distance(u, e);
            int crowd_ = d > SIEGE_REACH - 20 || d < SIEGE_TOO_NEAR || men_near(e->x, e->y, 60, FRIEND, ARMY) ? 0 : men_near(e->x, e->y, 70, ENEMY, ARMY) + (e->kind & SIEGE ? 10 : 0);
            if (crowd_ > most) { most = crowd_; best = e; }
        }
        if (best) { if (!player_note()->v[S_HOME]) { player_note()->v[S_HOME] = 1; say("fires_from_home", u, best->id, most); } attack(u, best); continue; }
        float d = distance(u, x, y), far_ = d - SIEGE_REACH + 60, wx = u->x + (x - u->x) * far_ / d, wy = u->y + (y - u->y) * far_ / d;
        if (far_ > 40 && gap(wx, wy, hx, hy) < 700 && reachable(u, wx, wy)) move(u, wx, wy);
    }
    return 1;
}
// Few of us at home and many of them outside: the gate is shut until they have gone or we are strong enough to go out. A camp has none
static void keep_gate(General *g) {
    enum { OUTSIDE = 900, MANY = 500, LONG_ENOUGH = 75 };
    Unit *gate = 0;
    float ex = 0, ey = 0, hx = 0, hy = 0;
    int theirs = 0, ours = 0;
    for (Unit *b = 0; (b = next(b, OWN, BUILDING)) != 0;) if (gate_door(b)) gate = b;
    if (!gate) { g->gate_shut = 0; return; }
    for (Unit *u = 0; (u = next(u, OWN | ENEMY, ARMY)) != 0;) if (!u->inside && distance(u, gate) < OUTSIDE) { int w = gold_of(u) + 1; if (u->side == OWN) { ours += w; hx += u->x * w; hy += u->y * w; } else { theirs += w; ex += u->x * w; ey += u->y * w; } }
    float strength = theirs == 0 ? 100 : ours == 0 ? 0 : odds(hx / ours, hy / ours, ex / theirs, ey / theirs);
    int shut = g->gate_shut ? strength < 1.5f && theirs > MANY / 2 : strength < 0.8f && theirs > MANY;
    if (shut == g->gate_shut || frame() - g->gate_at < LONG_ENOUGH || !set_gate(gate, !shut)) return;
    g->gate_shut = shut; g->gate_at = frame();
    why(shut ? "shuts_the_gate" : "opens_the_gate", "gold outside, ours at home, odds in percent", theirs, ours, strength > 99 ? 9999 : whole(strength * 100), 0);
}
static int trouble_on_the_land(const Faction *f, float *x, float *y) {   // gold of the enemies at that farm of ours that has most of them
    enum { ROUND = 350 };
    int most = 0;
    for (Unit *b = 0; (b = next(b, OWN, BUILDING)) != 0;) {
        int gold = is_one_of(b->name, f->plot_houses) ? gold_about(b->x, b->y, ROUND, ENEMY, 0) : 0;
        if (gold > most) { most = gold; *x = b->x; *y = b->y; }
    }
    return most;
}
// A few of them at our base or farms: the nearest battalions go, half as many again as there are enemies, and the armies do what they were
// doing. 1 when they are so many that everybody must come home
static int call_out(General *g, const Faction *f, int threat, float x, float y) {
    enum { ALARM = 150, QUIET = 50, FAR = 2200, AT_HAND = 700 };
    Squad *s = &g->squads[WATCH];
    Unit *u;
    int all = 0, out = 0, everybody;
    for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) if (follows(u, ARMY_A) || follows(u, ARMY_B) || follows(u, WATCH)) { int w = gold_of(u); all += w; if (note(u)->v[N_SQUAD] == WATCH) out += w; }
    everybody = threat > ALARM && threat * 100 > all * (g->squads[ARMY_A].goal == G_DEFEND ? KEEPS_ALL : CALLS_ALL);     // once at home they stay until it is a small matter
    int far_ = FAR;                                          // a farm is cheap to build again: only who stands near helps it
    if (!everybody && threat <= ALARM) { threat = trouble_on_the_land(f, &x, &y); far_ = AT_HAND; if (threat * 2 > all) threat = 0; }
    if (threat > ALARM && !everybody) s->rest = frame() + QUIET;
    if (everybody || frame() >= s->rest) {
        if (s->goal) { for (u = 0; (u = next(u, OWN, ARMY)) != 0;) if (note(u)->v[N_SQUAD] == WATCH) note(u)->v[N_SQUAD] = 0; set_goal(WATCH, s, NO_GOAL, g->home_x, g->home_y, everybody ? "too many for the watch: gold of the enemies, ours" : "they are gone", threat, all); }
        return everybody;
    }
    if (threat > ALARM) {
        while (out * 100 < threat * CALLS_WATCH) {
            Unit *best = 0;
            float least_ = (float)far_;
            for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) if (follows(u, ARMY_A) || follows(u, ARMY_B)) { float d = distance(u, x, y) * (u->kind & CAVALRY ? 0.6f : 1.0f); if (d < least_) { least_ = d; best = u; } }
            if (!best) break;
            note(best)->v[N_SQUAD] = WATCH; out += gold_of(best);
        }
        s->gold = out;
        if (out) set_goal(WATCH, s, G_DEFEND, x, y, "the watch goes: gold of the enemies, ours", threat, out);
    }
    if (s->goal) run_army(g, f, WATCH, 0.4f);
    return 0;
}
// They are far too many for us. Whoever runs at them as he leaves the hall only feeds them, so all wait
// by a house of ours that none of them is near, until together they can strike. 1 while they wait
static int wait_out(General *g, int q, Squad *s, const Spot *c, int gold, int threat) {
    enum { CLEAR = 750, LOOSE = 200, WAITING = 3 };
    int waits = s->stood == WAITING;
    Unit *u, *best = 0;
    float least_ = 1e9f;
    if (gold * 10 < threat * (waits ? 10 : 6)) for (Unit *b = 0; (b = next(b, OWN, BUILDING)) != 0;) {
        float d = distance(b, c->x, c->y) + distance(b, g->home_x, g->home_y);
        if (!finished(b)) continue;
        if (d < least_ && stands(b) && !nearest(b->x, b->y, CLEAR, ENEMY, TROOPS | HERO)) { least_ = d; best = b; }
    }
    if (!best) { if (waits) s->stood = 0; return 0; }
    if (!waits) { s->stood = WAITING; why("waits_for_more_men", "too many at home: gold of the enemies, ours", threat, gold, whole(best->x), whole(best->y)); }
    for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) if (follows(u, q) && claim(u, 3)) { if (distance(u, best) > LOOSE) walk(u, best->x, best->y); else if (u->order != GUARDING && !u->fighting) guard(u, u->x, u->y); }
    return 1;
}
// Has the push done what it went for, or can nothing be done there? Until then the army stays with it: one that asks every second where it
// is best now turns round every half minute and arrives nowhere. Whether it is too weak the odds tell when it meets them
static int achieved(const General *g, const Squad *s, const Spot *c) {
    enum { THERE = 600, TOO_LONG = 900, WITH_ENGINES = 2400, LATELY = 300 };
    Unit *b = s->kind == NO_SITE || s->kind == BASE_SITE ? 0 : house_on(s->x, s->y, s->kind);
    if (shunned(s->x, s->y) || (b && b->side != ENEMY)) return 1;
    if (frame() - s->goal_since > (s->stood == 2 ? WITH_ENGINES : TOO_LONG) && frame() - s->house_at > LATELY && s->mode == M_WALK) { why("shuns_a_place", "minutes there and nothing torn down", whole(s->x), whole(s->y), s->men, s->gold); shun(s->x, s->y); return 1; }
    return gap(c->x, c->y, s->x, s->y) < THERE && !houses_at(g, s->x, s->y, 700, 0) && !lair_at(s->x, s->y, 300) && (b || s->kind != POST_SITE);
}
// The most forward farm or outpost of ours, on our side of the middle, that no enemy is known to be near. From there the army is at his farms
// in half the time, and it keeps what we have taken. Before the keep if there is none
static void choose_gathering(General *g, const Faction *f, float ex, float ey) {
    enum { CLEAR = 600, KEEPS_FOR = 800 };
    int ours_ = gold_about(g->home_x, g->home_y, 1e6f, OWN, 0), feared = ours_ * CALLS_ALL / 100;     // the army is its own guard: a patrol of his that passes does not send it across the map to another farm
    int match = ours_ * 100 > his_army(g) * WAITS_FORWARD;   // else at home, by the towers
    float all = gap(g->home_x, g->home_y, ex, ey) + 1, best = -1e9f, x = g->home_x + (ex - g->home_x) / all * GATHER, y = g->home_y + (ey - g->home_y) / all * GATHER;
    for (Unit *b = 0; (b = next(b, OWN, BUILDING)) != 0;) {
        if (!match || !is_one_of(b->name, f->plot_houses) || !finished(b) || danger(g, b->x, b->y, CLEAR) > feared) continue;
        float ours = distance(b, g->home_x, g->home_y), his = distance(b, ex, ey);
        if (his < ours) continue;
        float score = ours - his + (gap(b->x, b->y, g->gather_x, g->gather_y) < 200 ? KEEPS_FOR : 0);
        if (score > best) { best = score; x = b->x + (ex - b->x) / (his + 1) * 80; y = b->y + (ey - b->y) / (his + 1) * 80; }
    }
    if (gap(x, y, g->gather_x, g->gather_y) > 100) why("gathers_at", "the most forward place that is quiet", whole(x), whole(y), whole(gap(x, y, g->home_x, g->home_y)), whole(all));
    g->gather_x = x; g->gather_y = y;
}
static void lead_armies(General *g, const Faction *f) {
    enum { ALARM = 250, PAUSE = 60, LONG_WAIT = 200, RICH = 3000 };
    float tx, ty, ex = g->home_x, ey = g->home_y;
    Target t;
    int threat = threat_at_home(g, &tx, &ty), q;
    int full = command_points() * 10 > command_point_limit() * 9;     // no more men are allowed: waiting gains nothing
    int minute = frame() / 300, enough = minute < 10 ? 600 + 120 * minute : 1800;      // two battalions of riders at 3:00. More would come too late; whether it is enough for the place is weighed there
    int all_home = call_out(g, f, threat, tx, ty);
    if (threat > ALARM) g->alarm = frame();
    if (!enemy_base(&ex, &ey)) { ex = g->home_x; ey = g->home_y; }
    choose_gathering(g, f, ex, ey);
    float rx = g->gather_x, ry = g->gather_y;
    for (q = ARMY_A; q <= ARMY_B; ++q) {
        Squad *s = &g->squads[q];
        Spot c = centre_of(q);
        int gold = 0, men = 0, late = 0, late_gold = 0, health = 0;
        for (Unit *u = 0; (u = next(u, OWN, TROOPS)) != 0;) if (follows(u, q)) { if (distance(u, c.x, c.y) < 700) { int w = gold_of(u); gold += w; ++men; health += whole(w / (fitness(u) + 0.01f)); } else { ++late; late_gold += gold_of(u); } }
        int led = 0, led_health = 0;                         // two battalions with three heroes are an army; one with a king is still one
        if (c.found && f->heroes_count) for (Unit *h = 0; (h = next(h, OWN, HERO)) != 0;) if (!(h->kind & SUMMONED) && distance(h, c.x, c.y) < 700) { led += gold_of(h); led_health += whole(gold_of(h) / (h->health + 0.01f)); }
        if (led > gold) { led_health = whole((float)led_health * gold / led); led = gold; }
        gold += led; health += led_health;
        s->men = men; s->gold = gold; s->weight = c.found; s->cx = c.x; s->cy = c.y;
        if (!c.found) { if (s->goal) set_goal(q, s, NO_GOAL, rx, ry, "nobody is left", 0, 0); continue; }
        int at_home = gap(c.x, c.y, g->home_x, g->home_y) < 1300;
        if (all_home && (at_home || gap(c.x, c.y, s->x, s->y) > 1200)) {
            Unit *any = nearest(c.x, c.y, TOGETHER, OWN, INFANTRY | CAVALRY);
            if (any && !reachable(any, tx, ty)) { tx = rx; ty = ry; }      // they stand before the shut gate: we wait behind it
            set_goal(q, s, G_DEFEND, tx, ty, "gold of the enemies at home, ours", threat, gold);
            if (!wait_out(g, q, s, &c, gold + late_gold, threat)) run_army(g, f, q, 0.4f);
            continue;
        }
        if (s->goal == G_PUSH) {
            if (s->mode == M_BACK && gap(c.x, c.y, g->home_x, g->home_y) < 900) { s->rest = frame() + PAUSE; set_goal(q, s, G_GATHER, rx, ry, "beaten back: gold left", gold, 0); }
            else if (s->mode != M_BACK && achieved(g, s, &c)) {
                t.gold = full ? 1 << 20 : gold;
                if (push_target(g, q, c.x, c.y, &t) && (full || gold * 5 >= t.need * 4)) set_goal(q, s, G_PUSH, t.x, t.y, "that is done, the best place now: gold needed, ours", t.need, gold);
                else { s->rest = frame() + PAUSE; set_goal(q, s, G_GATHER, rx, ry, "that is done, and it is too weak for the rest: gold needed, ours", t.need, gold); }
            }
        } else {
            if (s->goal != G_GATHER) set_goal(q, s, G_GATHER, rx, ry, "for the next push: gold, needed at least", gold, enough);
            int other = q == ARMY_A ? ARMY_B : ARMY_A, reinforces = g->squads[other].goal == G_PUSH && gold >= 600 && gold * 2 > g->squads[other].gold;
            int waited = frame() - s->goal_since > LONG_WAIT;
            t.gold = full ? 1 << 20 : gold;
            int fit = waited || gold * 100 >= health * PUSH_FIT, he_is_here = threat * 100 > gold * CALLS_ALL;
            if (frame() >= s->rest && gold >= enough && fit && !he_is_here && (late * 4 <= men || waited) && push_target(g, q, c.x, c.y, &t) && (gold * 10 >= t.need * 11 || (waited && gold * 10 >= t.need * 8) || full)) set_goal(q, s, G_PUSH, t.x, t.y, "the best place: gold needed, ours", t.need, gold);
            else if (reinforces && frame() >= s->rest) set_goal(q, s, G_PUSH, g->squads[other].x, g->squads[other].y, "after the first army: its gold, ours", g->squads[other].gold, gold);
        }
        run_army(g, f, q, full && money() > RICH ? 0.45f : 0.75f);     // whoever falls makes room for a better one, and the gold for him is there
    }
    // two armies that meet on the same errand are one
    Spot a = centre_of(ARMY_A), b = centre_of(ARMY_B);
    if (a.found && b.found && gap(a.x, a.y, b.x, b.y) < 450) for (Unit *u = 0; (u = next(u, OWN, TROOPS)) != 0;) if (note(u)->v[N_SQUAD] == ARMY_B) note(u)->v[N_SQUAD] = ARMY_A;
}

// ---- Who belongs where: new battalions go to the army that gathers, hurt ones to a Well, and partners join while there is time
// Players pull single battalions out while the rest stays: nine of ten riders come back from a fight. Those who died had a quarter of his worth about them
static int leaves_fight(const General *g, const Unit *u) {
    enum { ABOUT = 350, AT_HOME = 700 };                     // before the own keep there is no better place to go to
    if (!u->fighting || distance(u, g->home_x, g->home_y) < AT_HOME || gold_of(u) < DEAR || !nearest(u->x, u->y, ABOUT, ENEMY, TROOPS | HERO)) return 0;
    int his = gold_about(u->x, u->y, ABOUT, ENEMY, 0), ours = gold_about(u->x, u->y, ABOUT, FRIEND, 0), strength = whole(100 * fitness(u));
    int leaves = ours * 100 < his * LEAVES_AT || (strength < WORN && ours * 100 < his * STAYS_AT);
    if (leaves) say("leaves_a_fight", u, strength, his ? ours * 100 / his : 999);
    return leaves;
}
static void tend(General *g, const Faction *f) {
    enum { MENDED_BY = 700, JOIN_WITHIN = 700 };
    static const float HURT = SPENT_MEN * 0.01f, WHOLE = 0.9f;
    Unit *u, *o;
    int home_army = g->squads[ARMY_A].goal == G_PUSH && gap(g->squads[ARMY_A].x, g->squads[ARMY_A].y, g->home_x, g->home_y) > 900 ? ARMY_B : ARMY_A;
    for (u = 0; (u = next(u, OWN, ARMY)) != 0;) {
        Note *n = note(u);
        if (!n->v[N_BORN]) n->v[N_BORN] = frame();
        if (!fights(u) || role_of(f, u) & R_APART) continue;
        if (n->v[N_SQUAD] == 0) n->v[N_SQUAD] = home_army;
        Unit *well = nearest(u->x, u->y, 6000, FRIEND, HEALER);
        // Who has no healing house but a banner fills his ranks again wherever nobody fights: at home
        if (!well && u->level > 1 && u->kind & BATTALION) well = nearest(g->home_x, g->home_y, 100, OWN, BUILDING);
        if (n->v[N_STATE] == U_FIT && well && fitness(u) < HURT && u->kind & BATTALION) { n->v[N_STATE] = U_HURT; n->v[N_SINCE] = frame(); n->v[N_SQUAD] = home_army; say("goes_to_heal", u, whole(100 * fitness(u)), 0); }
        if (n->v[N_STATE] == U_LEFT) {
            enum { AWAY = 40 };
            float x = g->gather_x, y = g->gather_y;
            if (nearest(x, y, 500, ENEMY, TROOPS | HERO)) { x = g->home_x; y = g->home_y; }
            if (frame() - n->v[N_SINCE] > AWAY || distance(u, x, y) < 200) n->v[N_STATE] = U_FIT; else if (claim(u, 3)) walk(u, x, y);
        } else if (n->v[N_STATE] == U_FIT && leaves_fight(g, u)) { n->v[N_STATE] = U_LEFT; n->v[N_SINCE] = frame(); }
        if (n->v[N_STATE] == U_HURT) {
            if (!well || fitness(u) > WHOLE || frame() - n->v[N_SINCE] > MENDED_BY) { n->v[N_STATE] = U_FIT; say("is_fit", u, whole(100 * fitness(u)), frame() - n->v[N_SINCE]); }
            else if (claim(u, 3) && distance(u, well) > (well->kind & HEALER ? 130 : 350)) walk(u, well->x, well->y);
        }
    }
    for (u = 0; (u = next(u, OWN, BATTALION)) != 0;) {
        int breed = breed_of(f, u->name), q = note(u)->v[N_SQUAD];
        const char *partner = breed < 0 ? 0 : f->breeds[breed].partner;
        if (!partner || u->fighting || q > ARMY_B || (g->squads[q].goal != G_GATHER && gap(u->x, u->y, g->home_x, g->home_y) > 900) || fitness(u) < 0.7f || nearest(u->x, u->y, 500, ENEMY, ARMY)) continue;
        for (o = 0; (o = next(o, OWN, BATTALION)) != 0;) {
            if (!same_text(o->name, partner) || o->fighting || note(o)->v[N_SQUAD] > ARMY_B || fitness(o) < 0.7f || distance(u, o) > JOIN_WITHIN || (note(o)->v[N_STATE] == U_JOINING && note(o)->v[N_SINCE] != u->id)) continue;
            if (!claim(u, 3) || !claim(o, 3)) continue;
            if (note(u)->v[N_STATE] != U_JOINING) say("joins", u, o->id, whole(distance(u, o)));
            note(u)->v[N_STATE] = note(o)->v[N_STATE] = U_JOINING; note(u)->v[N_SINCE] = o->id; note(o)->v[N_SINCE] = u->id;
            if (o->order == MOVING && distance(u, o) > 100) stop(o);
            combine(u, o);
            break;
        }
        if (!o && note(u)->v[N_STATE] == U_JOINING) note(u)->v[N_STATE] = U_FIT;
    }
    for (o = 0; (o = next(o, OWN, BATTALION)) != 0;) if (note(o)->v[N_STATE] == U_JOINING && !unit(note(o)->v[N_SINCE])) note(o)->v[N_STATE] = U_FIT;
}
// Whoever was called by a power fights where he stands, and then tears down what is near
static void lead_the_called() {
    for (Unit *u = 0; (u = next(u, OWN, SUMMONED)) != 0;) {
        if (u->inside || !(u->kind & ARMY) || !claim(u, 3)) continue;
        Unit *e = nearest(u->x, u->y, 700, ENEMY, ARMY), *b = e ? 0 : next_house(u->x, u->y, 1500, u->target);
        if (e) { if (!u->fighting) attack_move(u, e->x, e->y); } else if (b) attack(u, b);
    }
}
static void count_losses(General *g) {                       // one line for each battalion that is gone: what it was doing, where, how far from home
    int i;
    for (i = 0; i < g->rolled; ++i) {
        const Rolled *r = &g->roll[i];
        if (!unit(r->id) && !r->joining) why("lost", r->name, r->squad * 100 + r->goal * 10 + r->mode, r->gold, whole(gap(r->x, r->y, g->home_x, g->home_y)), danger(g, r->x, r->y, 400));
    }
    g->rolled = 0;
    for (Unit *u = 0; (u = next(u, OWN, TROOPS)) != 0 && g->rolled < MOST_ROLL;) {
        if (!fights(u) || !(u->kind & (BATTALION | MONSTER))) continue;
        Rolled *r = &g->roll[g->rolled++];
        r->id = u->id; r->squad = note(u)->v[N_SQUAD]; r->goal = g->squads[r->squad].goal; r->mode = g->squads[r->squad].mode; r->gold = gold_of(u); r->x = u->x; r->y = u->y; r->name = u->name;
        r->joining = note(u)->v[N_STATE] == U_JOINING;
    }
}
static void goals(General *g, const Faction *f) {
    count_losses(g);
    int have[MOST_BREEDS], total = battalions(f, have);
    look_about(g);
    tend(g, f);
    for (int q = RAID_A; q <= TAKE_C; ++q) run_errand(g, q);
    send_errands(g, f, total);
    keep_gate(g);
    watch_gates(g);
    lead_armies(g, f);
    lead_the_called();
}

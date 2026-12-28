// How a squad walks, forms up, fights and falls back. The specialists (cavalry, pikes, shields, siege, leaders, hunters) claim with a higher
// priority and take a battalion from here for as long as they have something better for it.
enum { GIVEN_UP = 600, NEAR_ENOUGH = 700, FORM_AT = 420, CONTACT = 260 };

enum SiteKind { NO_SITE, FARM_SITE, POST_SITE, BASE_SITE };
static int site_kind(const char *name) { return contains(name, "EconomyPlotFlag") ? FARM_SITE : contains(name, "OutpostFlag") || contains(name, "ExpansionFlag") ? POST_SITE : contains(name, "CastleFlag") || contains(name, "CampFlag") ? BASE_SITE : NO_SITE; }

static int lair_at(float x, float y, float radius) {
    float lx, ly;
    const char *name;
    for (int i = 0; i < MOST_SITES && (name = site(i, &lx, &ly)) != 0; ++i) if (contains(name, "Lair") && !mine()->cleared[i] && gap(x, y, lx, ly) < radius) return 1;
    return 0;
}
// The next point on the way: round the first lair beside the straight line, for two wargs kill half of a battalion that passes them
static Spot way_round_lairs(const Unit *walker, float x, float y, float gx, float gy) {
    static const float CLEAR = 330, ROUND = 430, PAST = 50;
    Spot via = {gx, gy, 1};
    float l = gap(x, y, gx, gy), least = l, lx, ly;
    const char *name;
    if (l < 1) return via;
    float dx = (gx - x) / l, dy = (gy - y) / l;
    for (int i = 0; (name = site(i, &lx, &ly)) != 0; ++i) {
        float along = (lx - x) * dx + (ly - y) * dy, off = (ly - y) * dx - (lx - x) * dy;
        if (!contains(name, "Lair") || (i < MOST_SITES && mine()->cleared[i]) || off > CLEAR || off < -CLEAR || along < PAST || along >= least) continue;
        float side = off > 0 ? -ROUND : ROUND;               // on the side on which the line passes it, or on the other when there is no way
        float ax = lx - dy * side, ay = ly + dx * side, bx = lx + dy * side, by = ly - dx * side;
        int a = reachable(walker, ax, ay);
        if (!a && !reachable(walker, bx, by)) continue;
        least = along; via.x = a ? ax : bx; via.y = a ? ay : by;
    }
    return via;
}
// A detour is walked to its end: worked out anew every second it would lie now left, now right of the lair, and nobody would get anywhere
static Spot next_point(Squad *s, const Unit *walker, float x, float y) {
    enum { THERE = 140 };
    if (s->detour && gap(x, y, s->vx, s->vy) > THERE) { Spot kept = {s->vx, s->vy, 1}; return kept; }
    Spot via = way_round_lairs(walker, x, y, s->x, s->y);
    s->detour = gap(via.x, via.y, s->x, s->y) > 1; s->vx = via.x; s->vy = via.y;
    return via;
}
// Every spearman a rider gallops over takes a third of his life. 1 when some stood in the way and he was sent round them, or back
static int spears_ahead(Unit *u, float x, float y) {
    enum { AHEAD_ = 320, WIDE = 110, ROUND = 200, CLEAR = 130, BACK = 200 };
    float l = distance(u, x, y), least_ = l < AHEAD_ ? l : AHEAD_, best = 1e9f, bx = 0, by = 0;
    if (l < 1 || !(u->kind & CAVALRY)) return 0;
    float dx = (x - u->x) / l, dy = (y - u->y) / l;
    Unit *first = 0;
    for (Unit *e = 0; (e = next(e, ENEMY, PIKE)) != 0;) {
        float ex = e->x - u->x, ey = e->y - u->y, along = ex * dx + ey * dy, aside = ex * dy - ey * dx;
        if (e->inside || along < 0 || along > least_ || aside > WIDE || aside < -WIDE) continue;
        least_ = along; first = e;
    }
    if (!first) return 0;
    for (int side = -1; side <= 1; side += 2) {
        float ax = first->x - dy * side * ROUND, ay = first->y + dx * side * ROUND, way = distance(u, ax, ay) + gap(ax, ay, x, y);
        if (way < best && reachable(u, ax, ay) && !nearest(ax, ay, CLEAR, ENEMY, PIKE)) { best = way; bx = ax; by = ay; }
    }
    if (best > 2 * l + 2 * ROUND) {
        float d = distance(u, first) + 1;
        bx = u->x; by = u->y;
        if (d < BACK) { bx += (u->x - first->x) * BACK / d; by += (u->y - first->y) * BACK / d; }
    }
    move(u, bx, by);
    return 1;
}
static void walk(Unit *u, float x, float y) { if (!spears_ahead(u, x, y)) move(u, x, y); }

// Is there a way to the foot of a flag or house? The spot it stands on counts as blocked, so ask for one in front of it
static int way_to_foot(const Unit *u, float x, float y) {
    float d = distance(u, x, y);
    return d < 110 || reachable(u, x + (u->x - x) * 90 / d, y + (u->y - y) * 90 / d) || reachable(u, x + 90, y) || reachable(u, x - 90, y);
}

static int shunned(float x, float y) {
    const General *g = mine();
    for (int i = 0; i < SHUNS; ++i) if (frame() < g->shun_until[i] && gap(x, y, spot_x(g->shun[i]), spot_y(g->shun[i])) < 60) return 1;
    return 0;
}
static void shun(float x, float y) {
    General *g = mine();
    if (shunned(x, y)) return;
    g->shun[g->shun_next] = spot(x, y); g->shun_until[g->shun_next] = frame() + GIVEN_UP; g->shun_next = (g->shun_next + 1) % SHUNS;
}

// His gate opens for his own men and shuts again. Only a way that lasts is one: whoever runs for each opening stands before the gate again
static void watch_gates(General *g) {
    float x, y;
    Unit *any = 0;
    for (Unit *u = 0; (u = next(u, OWN, INFANTRY | CAVALRY)) != 0;) if (!u->inside && u->kind & BATTALION && (!any || note(u)->v[N_SQUAD] == ARMY_A)) { any = u; if (note(u)->v[N_SQUAD] == ARMY_A) break; }
    for (int p = 0; any && p < MOST_PLAYERS; ++p) if (is_enemy_player(p) && base_of(p, &x, &y)) {
        if (!way_to_foot(any, x, y)) { g->open[p] = 0; g->walled = frame(); } else if (!g->open[p]) g->open[p] = frame();
    }
}
static int is_shut(int p) { enum { LASTS = 50 }; return !mine()->open[p] || frame() - mine()->open[p] < LASTS; }
static int shut_at(float x, float y) {                       // is this the base of an enemy who has shut us out?
    float bx, by;
    for (int p = 0; p < MOST_PLAYERS; ++p) if (is_enemy_player(p) && base_of(p, &bx, &by) && gap(x, y, bx, by) < 100) return is_shut(p);
    return 0;
}

// ---- What is torn down first: a hall that makes troops, then the keep, which brings the rest back within a minute, then towers and all else
static Unit *next_house(float x, float y, float radius, int begun, const Unit *who = 0) {   // who: only houses he can get to
    Unit *best = 0;
    float least_ = 1e9f;
    for (Unit *b = 0; (b = next(b, ENEMY, BUILDING)) != 0;) {
        float d = distance(b, x, y);
        if (!stands(b) || d > radius || (b->id == mine()->hopeless && frame() < mine()->hopeless_until)) continue;
        d += (makes_troops(b) ? 0 : named(b, "Keep") ? 300 : named(b, "Tower") ? 450 : 600) - (b->id == begun ? 500 : 0) + 200 * b->health;
        if (d < least_ && (!who || way_to_foot(who, b->x, b->y))) { least_ = d; best = b; }
    }
    return best;
}
// Our engines: where a castle is shut, nobody else can open it. No sword so much as scratches a gate. If they are still at home the army
// goes back for them, for alone they do not get there
static int can_open();                                       // goals.cpp
static int openers();
static Spot engine_party() {
    Spot e = {0, 0, 0};
    for (Unit *u = 0; (u = next(u, OWN, SIEGE | HERO | MONSTER)) != 0;) if ((u->kind & SIEGE ? siege_engine(u) : throws_stones(u)) && !u->inside) { e.x += u->x; e.y += u->y; ++e.found; }
    if (e.found) { e.x /= e.found; e.y /= e.found; }
    return e;
}
static void stand_by_engines(int q, Squad *s, const Spot *e) {
    enum { BEFORE = 130, LOOSE = 190 };
    float l = gap(e->x, e->y, s->x, s->y) + 1, x = e->x + (s->x - e->x) / l * BEFORE, y = e->y + (s->y - e->y) / l * BEFORE;
    if (s->stood != 2) { s->stood = 2; why("covers_the_engines", "the castle is shut: engines", e->found, s->men, whole(x), whole(y)); }
    for (Unit *u = 0; (u = next(u, OWN, TROOPS)) != 0;) if (follows(u, q) && claim(u, 3)) { if (distance(u, x, y) > LOOSE) walk(u, x, y); else if (u->order != GUARDING && !u->fighting) guard(u, u->x, u->y); }
}

// Those whose blows open a gate go for it, the others stand behind them and keep the enemy off. 0: there is no gate in sight or nobody who can
static const float SOUND = 0.4f;                             // below that a troll goes home (trolls.cpp)
static int breaks_gates(const Faction *f, const Unit *u) { return fights(u) && role_of(f, u) & R_BREACH && u->health > SOUND; }
// An army before a shut castle in which for a minute nobody has struck at a wall, gate or tower only stands about: it goes, to his farms for
// one, and comes back when more of us can open the castle, or after five minutes. 1 while it has reason to stay
static int works_on_castle(const Faction *f, Squad *s) {
    enum { ROUND = 1100, IDLE = 300, AGAIN = 1500 };
    int away = frame() - s->wall_seen;                        // it has just come, or it fought: only the time it stands here counts
    if (away > IDLE) s->wall_at = frame(); else if (away > 10) s->wall_at += away;
    s->wall_seen = frame();
    for (Unit *u = 0; (u = next(u, OWN, ARMY)) != 0;) if (u->fighting && ((u->kind & SIEGE && siege_engine(u)) || throws_stones(u) || breaks_gates(f, u))) {
        const Unit *b = unit(u->target);
        if (b && b->side == ENEMY && b->kind & BUILDING && distance(b, s->x, s->y) < ROUND) s->wall_at = s->house_at = frame();
    }
    if (frame() - s->wall_at < IDLE) return 1;
    General *g = mine();
    g->held = openers(); g->held_until = frame() + AGAIN; s->wall_seen = 0;
    why("leaves_the_gate", "nobody has worked on it for a minute: who could, men", g->held, s->men, whole(s->x), whole(s->y));
    shun(s->x, s->y);
    return 0;
}
static int break_in(const Faction *f, int q, Squad *s, const Spot *c) {
    enum { BEHIND = 170, LOOSE = 150, ENOUGH_OF_THEM = 2 };
    Unit *u, *gate = 0;
    int breakers = 0;
    for (u = 0; (u = next(u, ENEMY, BUILDING)) != 0;) if (gate_door(u) && distance(u, s->x, s->y) < 1100 && (!gate || distance(u, c->x, c->y) < distance(gate, c->x, c->y))) gate = u;
    for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) breakers += follows(u, q) && breaks_gates(f, u);
    if (!gate || breakers < ENOUGH_OF_THEM) return 0;
    if (s->house != gate->id) { s->house = gate->id; why("breaks_the_gate", "who can, men, hit points of the gate", breakers, s->men, whole(gate->hp), q); }
    float l = gap(gate->x, gate->y, s->x, s->y) + 1, x = gate->x + (gate->x - s->x) / l * BEHIND, y = gate->y + (gate->y - s->y) / l * BEHIND;
    for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) {
        if (!follows(u, q) || !claim(u, 3)) continue;
        if (breaks_gates(f, u)) attack(u, gate);
        else if (distance(u, x, y) > LOOSE) walk(u, x, y);
        else if (u->order != GUARDING && !u->fighting) guard(u, u->x, u->y);
    }
    return 1;
}
static void change_mode(int q, Squad *s, int mode, float strength) {
    static const char *const NAMES[] = {"walks", "forms_up", "fights", "falls_back"};
    if (s->mode == mode && s->since) return;
    s->mode = mode; s->since = frame();
    why(NAMES[mode], "odds in percent, men, gold", strength > 99 ? 9999 : whole(strength * 100), s->men, s->gold, q);
}
// The line across the way to the enemy, shooters behind it, riders beside them on the side with more room
static void form_up(const Faction *f, int q, const Squad *s, const Spot *c) {
    if (orders_left() < 10) return;                          // a tidy line is worth less than the orders for a retreat
    enum { WIDTH = 70, DEPTH = 85, FLANK = 230, THERE = 45 };
    float l = gap(c->x, c->y, s->fx, s->fy) + 1, dx = (s->fx - c->x) / l, dy = (s->fy - c->y) / l;
    int placed[3] = {0, 0, 0};
    for (Unit *u = 0; (u = next(u, OWN, TROOPS)) != 0;) {
        if (!follows(u, q) || !claim(u, 3)) continue;
        int role = role_of(f, u), row = role & R_RIDE ? 2 : role & R_FOOT || u->kind & MONSTER ? 0 : 1, n = placed[row]++;
        float side = (n + 1) / 2 * (n & 1 ? -1.0f : 1.0f) * WIDTH, ahead = row == 0 ? 60.0f : 60.0f - DEPTH;
        if (row == 2) { side = (float)(FLANK + n / 2 * WIDTH); if (n & 1) side = -side; }
        float x = c->x + dx * ahead - dy * side, y = c->y + dy * ahead + dx * side;
        if (u->fighting * 2 > u->men) continue;
        if (distance(u, x, y) > THERE) walk(u, x, y); else face(u, s->fx, s->fy);
    }
}
// Riders whom `cavalry` leaves alone: at shooters and engines no spear stands beside, else they wait behind the line
static void ride_round(Unit *u, const Squad *s, const Spot *c) {
    Unit *prey_ = 0;
    float least_ = 700;
    for (Unit *e = 0; (e = next(e, ENEMY, ARMY)) != 0;) {
        if (e->inside || e->kind & (PIKE | FLYER | MONSTER) || !(e->kind & (ARCHER | SIEGE) || e->kind & CAVALRY) || nearest(e->x, e->y, 120, ENEMY, PIKE)) continue;
        float d = distance(u, e) - (e->id == u->target ? 80 : 0) - (e->kind & SIEGE ? 200 : 0);
        if (d < least_) { least_ = d; prey_ = e; }
    }
    if (prey_) { if (distance(u, prey_) < 90 || !spears_ahead(u, prey_->x, prey_->y)) attack(u, prey_); return; }
    if (u->fighting && !nearest(u->x, u->y, 110, ENEMY, PIKE)) return;
    float l = gap(c->x, c->y, s->fx, s->fy) + 1, x = c->x - (s->fx - c->x) / l * 120, y = c->y - (s->fy - c->y) / l * 120;
    if (distance(u, x, y) > 100) walk(u, x, y);
}
// Whoever is far from the others does not run at the enemy alone: he goes where the next army gathers, unless they are winning or he is caught
static int comes_late(Unit *u, const Spot *c, float strength, const General *g) {
    enum { LATE = 650, CAUGHT = 220 };
    static const float WINNING = 1.5f;
    if (strength > WINNING || distance(u, c->x, c->y) < LATE || u->fighting || nearest(u->x, u->y, CAUGHT, ENEMY, TROOPS | HERO)) return 0;
    if (distance(u, g->gather_x, g->gather_y) > 200) walk(u, g->gather_x, g->gather_y); else if (u->order == MOVING) stop(u);
    return 1;
}
static void fight_on(const General *g, const Faction *f, int q, const Squad *s, const Spot *c, float strength) {
    enum { SHOOTERS_WAIT = 10 };                             // frames: they start after the line and so stand behind it
    int age = frame() - s->since;
    for (Unit *u = 0; (u = next(u, OWN, TROOPS)) != 0;) {
        if (!follows(u, q) || !claim(u, 3)) continue;
        int role = role_of(f, u);
        if (comes_late(u, c, strength, g)) continue;
        if (role & R_RIDE) { ride_round(u, s, c); continue; }
        if (role == R_SHOOT && age < SHOOTERS_WAIT) continue;
        if (u->fighting * 3 < u->men) attack_move(u, s->fx, s->fy);
    }
}
// Every battalion at the same house, unless an enemy is beside it
static void raze_on(const Faction *f, int q, Squad *s, Unit *house) {
    enum { NO_DENT = 100 };
    if (house->id != s->house) { why("razes", house->name, house->id, whole(house->hp), s->men, q); s->house = house->id; s->house_hp = whole(house->hp); s->house_at = frame(); }
    if (whole(house->hp) < s->house_hp - 50) { s->vain = 0; s->house_hp = whole(house->hp); s->house_at = frame(); }
    if (frame() - s->house_at > NO_DENT) { mine()->hopeless = house->id; mine()->hopeless_until = frame() + GIVEN_UP; s->house = 0; why("gives_up_a_house", house->name, house->id, whole(house->hp), s->men, q); if (++s->vain >= 2) { s->vain = 0; shun(s->x, s->y); } return; }   // behind a wall, or mended faster than we strike
    for (Unit *u = 0; (u = next(u, OWN, TROOPS)) != 0;) {
        if (!follows(u, q) || !claim(u, 3)) continue;
        int at_it = u->target == house->id;
        Unit *e = nearest(u->x, u->y, at_it ? 130 : u->range > 250 ? u->range : 250, ENEMY, TROOPS | HERO);
        if (e && role_of(f, u) & R_RIDE && e->kind & PIKE) e = 0;
        if (e == 0) attack(u, house); else if (at_it || !u->fighting) attack_move(u, e->x, e->y);
    }
}
static void walk_on(int q, Squad *s, const Spot *c) {
    enum { AHEAD_BY = 260, SPREAD = 200 };
    Unit *any = 0, *u;
    for (u = 0; (u = next(u, OWN, TROOPS)) != 0 && !any;) if (follows(u, q) && distance(u, c->x, c->y) < TOGETHER) any = u;
    if (!any) return;
    Spot via = next_point(s, any, c->x, c->y);
    float left = gap(c->x, c->y, via.x, via.y);
    for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) {
        if (!follows(u, q) || !claim(u, 3)) continue;
        float d = distance(u, via.x, via.y);
        if (distance(u, c->x, c->y) > NEAR_ENOUGH && d > left) { walk(u, c->x, c->y); continue; }      // behind: after the others, not round them
        if (d < SPREAD || (left - d > AHEAD_BY && left > 400)) { if (u->order == MOVING) stop(u); continue; }   // there, or too far ahead of the others
        walk(u, via.x, via.y);
    }
}
static void fall_back(int q, const Squad *s, const Spot *c, const General *g) {
    Spot foe = {s->fx, s->fy, 1}, to = shelter(c, &foe);
    if (!to.found) { to.x = g->home_x; to.y = g->home_y; }
    for (Unit *u = 0; (u = next(u, OWN, TROOPS)) != 0;) if (follows(u, q) && claim(u, 3)) walk(u, to.x, to.y);
}
// Forming up costs seconds under fire: only whose shooters are the stronger ones can afford it
static int outshot(float x, float y) {
    int balance = 0;
    for (Unit *u = 0; (u = next(u, FRIEND | ENEMY, ARCHER)) != 0;) if (!u->inside && distance(u, x, y) < NEAR_ENOUGH) balance += u->side == ENEMY ? gold_of(u) : -gold_of(u);
    return balance > 0;
}
// Too weak to meet them, at home: nobody runs at them one by one as he leaves the hall. All stand together by the keep, on the side of our
// towers, and strike as one body when they come that near. 1 while they stand
static int stand_at_home(General *g, int q, Squad *s) {
    enum { STRIKES_AT = 380, TOGETHER_AT = 230, FROM_KEEP = 150 };
    float tx = 0, ty = 0;
    int towers = 0, all = 0;
    for (Unit *b = 0; (b = next(b, OWN, BUILDING)) != 0;) if (b->range > 0 && finished(b) && !named(b, "Keep") && distance(b, g->home_x, g->home_y) < 700) { tx += b->x; ty += b->y; ++towers; }
    if (towers) { tx /= towers; ty /= towers; } else { tx = s->fx; ty = s->fy; }
    float l = gap(tx, ty, g->home_x, g->home_y) + 1, x = g->home_x + (tx - g->home_x) / l * FROM_KEEP, y = g->home_y + (ty - g->home_y) / l * FROM_KEEP;
    Unit *u, *near_ = nearest(x, y, STRIKES_AT, ENEMY, TROOPS | HERO);
    for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) if (follows(u, q)) ++all;
    if (near_ || !all) return 0;
    for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) if (follows(u, q) && claim(u, 3)) { if (distance(u, x, y) > TOGETHER_AT) walk(u, x, y); else if (u->order != GUARDING && !u->fighting) guard(u, u->x, u->y); }
    if (s->stood != 1) { s->stood = 1; why("stands_at_home", "too weak to go out: battalions, towers beside them", all, towers, whole(x), whole(y)); }
    return 1;
}
// One second of an army. `brave`: how bad the odds may be
static void run_army(General *g, const Faction *f, int q, float brave) {
    enum { RAZE_WITHIN = 1000, FORMS_FOR = 25, HOLDS_FOR = 20, LOST_SIGHT = 10 };
    Squad *s = &g->squads[q];
    Spot c = centre_of(q);
    if (!c.found) { s->since = 0; return; }
    Spot foe = foes_near(c.x, c.y, NEAR_ENOUGH);
    float strength = foe.found ? odds(c.x, c.y, foe.x, foe.y) : 100, to_foe = foe.found ? gap(c.x, c.y, foe.x, foe.y) : 9999, home = gap(c.x, c.y, g->home_x, g->home_y);
    int age = frame() - s->since, may_go_back = home > 700 && s->goal != G_DEFEND;
    if (foe.found) { Unit *any = nearest(c.x, c.y, TOGETHER, OWN, INFANTRY | CAVALRY); if (any && !reachable(any, foe.x, foe.y)) foe.found = 0; }      // behind a wall: nobody runs at whom he cannot reach
    // Whoever only gathers is not drawn out by an enemy who passes
    if (s->goal == G_GATHER && foe.found && to_foe > CONTACT && gap(foe.x, foe.y, s->x, s->y) > 700 && strength < STRONGER) foe.found = 0;
    if (foe.found) { s->fx = foe.x; s->fy = foe.y; }
    if (!s->since) change_mode(q, s, M_WALK, strength);
    if (s->goal == G_DEFEND && foe.found && strength < 1 && home < 1200 && stand_at_home(g, q, s)) return;
    if (s->stood == 1) s->stood = 0;
    if (foe.found < FEW) {
        if ((s->mode == M_FORM && age > LOST_SIGHT) || (s->mode == M_FIGHT && age > HOLDS_FOR) || (s->mode == M_BACK && home < 500)) change_mode(q, s, M_WALK, strength);
    } else switch (s->mode) {
        case M_WALK: change_mode(q, s, may_go_back && strength < brave ? M_BACK : to_foe > FORM_AT && strength < FAR_STRONGER && !outshot(c.x, c.y) ? M_FORM : M_FIGHT, strength); break;   // nobody forms up against a few
        case M_FORM: if (may_go_back && strength < brave) change_mode(q, s, M_BACK, strength); else if (age > FORMS_FOR || to_foe < CONTACT || outshot(c.x, c.y)) change_mode(q, s, M_FIGHT, strength); break;
        case M_FIGHT: if (may_go_back && strength < brave * 0.65f && age > HOLDS_FOR / 2) change_mode(q, s, M_BACK, strength); break;
        case M_BACK: if (!may_go_back || strength > brave * 1.6f) change_mode(q, s, to_foe > FORM_AT ? M_FORM : M_FIGHT, strength); break;
    }
    // At the goal with nobody left to fight, or far stronger than they are: tear it down
    if (s->mode != M_BACK && s->goal == G_PUSH && gap(c.x, c.y, s->x, s->y) < RAZE_WITHIN && (foe.found < FEW || strength > STRONGER)) {
        Unit *any = nearest(c.x, c.y, TOGETHER, OWN, INFANTRY | CAVALRY), *house = shut_at(s->x, s->y) ? 0 : next_house(c.x, c.y, RAZE_WITHIN, s->house, any);
        if (!house && next_house(c.x, c.y, RAZE_WITHIN, s->house) && works_on_castle(f, s)) {
            if (break_in(f, q, s, &c)) return;
            Spot e = engine_party();
            if (e.found && can_open()) { stand_by_engines(q, s, &e); return; }
            shun(s->x, s->y);
            why("turns_away", "the castle is shut and there are no engines", s->men, s->gold, whole(s->x), whole(s->y));
        }
        if (house) { raze_on(f, q, s, house); return; }
        if (foe.found < FEW && gap(c.x, c.y, s->x, s->y) < 500 && (s->kind == POST_SITE || s->kind == FARM_SITE) && !houses_at(g, s->x, s->y, 260, 0)) {   // bare land: its lair first, then one stands on the flag until it is ours
            Unit *lair = 0, *first = 0;
            for (Unit *b = 0; (b = next(b, ANYONE, BUILDING)) != 0 && !lair;) if (named(b, "Lair") && distance(b, s->x, s->y) < 350) lair = b;
            if (lair) { raze_on(f, q, s, lair); return; }
            for (Unit *u = 0; (u = next(u, OWN, TROOPS)) != 0;) if (follows(u, q) && (!first || distance(u, s->x, s->y) < distance(first, s->x, s->y))) first = u;
            if (first && claim(first, 3) && distance(first, s->x, s->y) > 40) { move(first, s->x, s->y); return; }
        } else if (foe.found < FEW && gap(c.x, c.y, s->x, s->y) < 500) { shun(s->x, s->y); why("nothing_to_raze", "at the goal", s->men, s->gold, whole(s->x), whole(s->y)); }
    }
    switch (s->mode) {
    case M_WALK: walk_on(q, s, &c); break;
    case M_FORM: form_up(f, q, s, &c); break;
    case M_FIGHT: fight_on(g, f, q, s, &c, strength); break;
    case M_BACK: fall_back(q, s, &c, g);
    }
}

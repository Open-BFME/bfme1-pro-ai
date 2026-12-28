// What to buy, where to build, what to tear down. The strategy is a list; the first step that is not fulfilled and can go on is bought
// or saved for, and nothing after it before that. What was lost is wanted again. Houses count from the moment they are begun.
enum { PASS_ON, SAVE_FOR_IT };                               // what a step says to those after it
enum { NEAR_HOME = 900, SOON = 600, OPENING = 1500, MIX_RULES = 2100 /* from then on losses are made good as the mix wants it, not as the opening did */ };

static int is_one_of(const char *name, const char *const *names) { for (; *names; ++names) if (same_text(name, *names)) return 1; return 0; }
static int bit_of(const char *name) { unsigned sum = 0; while (*name) sum = sum * 9 + *name++; return 1 << sum % 31; }   // a set of house names in one script counter; test_general.cpp checks that no two houses of a faction share a bit
static int in_making(const char *what) {
    int n = 0;
    for (Unit *b = 0; (b = next(b, OWN, BUILDING)) != 0;) for (int i = 0; making(b, i); ++i) n += same_text(making(b, i), what);
    return n;
}
static int count_of(const char *what) {
    int n = 0;
    for (Unit *u = 0; (u = next(u, OWN, BUILDING | ARMY)) != 0;) n += same_text(u->name, what);
    return n;
}
static int spend(Unit *seller, const char *what, const char *because) {
    int state = sale(seller, what), before = money(), cost = price(seller, what);
    if (state == NO_MONEY) return SAVE_FOR_IT;
    if (state != FOR_SALE || !buy(seller, what)) return PASS_ON;
    why(what, because, cost, before, count_of(what), in_making(what));
    if (frame() > OPENING) mine()->spent_all += cost;
    return SAVE_FOR_IT;                                      // one purchase of the list a second
}

// ---- Plots
static int step_fortify(const General *g, const Step *step) {   // towards the enemy first
    Unit *best = 0;
    float least_ = 1e9f, ex, ey;
    if (count_of(step->what) >= step->many || !enemy_base(&ex, &ey)) return PASS_ON;
    for (Unit *p = 0; (p = next(p, OWN, PLOT)) != 0;) if (sale(p, step->what) != NOT_SOLD_HERE && distance(p, g->home_x, g->home_y) < NEAR_HOME && men_near(p->x, p->y, 400, ENEMY, ARMY) <= 3 && distance(p, ex, ey) < least_)     /* not under their swords */ { least_ = distance(p, ex, ey); best = p; }
    return best ? spend(best, step->what, "towards the enemy") : PASS_ON;
}
static int due(const Step *s) { return s->from <= frame() + SOON; }
static int wanted_of(const Strategy *s, const Step *step) {  // how many of its house a step asks for now
    int n = step->many;
    for (int i = 0; i < s->count; ++i) if (s->steps[i].kind == RETIRE && frame() >= s->steps[i].from && s->steps[i].many < n && same_text(s->steps[i].what, step->what)) n = s->steps[i].many;
    return n;
}
static int still_wanted(const Faction *f, const Strategy *s) {   // plots that houses other than farms will need soon
    int n = 0, i, k;
    for (i = 0; i < s->count; ++i) {
        const Step *a = &s->steps[i];
        if (a->kind != BUILD || is_one_of(a->what, f->farms) || !due(a) || mine()->spent & bit_of(a->what)) continue;
        int have = count_of(a->what), larger = 0, many = wanted_of(s, a);
        for (k = 0; k < i; ++k) if (s->steps[k].kind == BUILD && same_text(s->steps[k].what, a->what)) larger = s->steps[k].many;   // only what this step adds
        if (many > (have > larger ? have : larger)) n += many - (have > larger ? have : larger);
    }
    return n;
}
static Unit *plot_for(const General *g, const char *what, int farm, int *free) {   // halls stand at home, farms wherever there is room
    Unit *best = 0;
    float least = 1e9f;
    *free = 0;
    for (Unit *p = 0; (p = next(p, OWN, PLOT)) != 0;) {
        if (sale(p, what) == NOT_SOLD_HERE) continue;
        float d = distance(p, g->home_x, g->home_y);
        ++*free;
        if (men_near(p->x, p->y, 250, ENEMY, ARMY) > 3) continue;
        if (farm && d > NEAR_HOME) d -= 3000;                // leave the plots at home to the halls while there are others
        if (d < least) { least = d; best = p; }
    }
    return best;
}
static int spent(const Unit *b) {         // a house that has nothing left for us: all it sells is bought
    const char *what;
    int sells = 0;
    for (int i = 0; (what = offer(b, i)) != 0; ++i) {
        ++sells;
        if (sale(b, what) != HAVE_IT) return 0;
    }
    return sells > 0 && !making(b, 0);
}
static void make_room(General *g, const Faction *f, const Strategy *s, const char *what) {
    enum { PAUSE = 100 };
    Unit *worst = 0;
    int farms = 0, last = 0, i, outside = 0;
    for (i = 0; f->plot_houses[i]; ++i) outside += count_of(f->plot_houses[i]);
    int fewest = outside >= 4 ? 1 : outside == 3 ? 2 : 3;     // a small camp lives on the land outside and keeps its plots for halls
    if (frame() - g->sold_at < PAUSE && g->sold_at) return;
    for (Unit *b = 0; (b = next(b, OWN, BUILDING)) != 0;) if (finished(b)) {
        if (is_one_of(b->name, f->farms)) ++farms;
        else if (spent(b)) { g->spent |= bit_of(b->name); if (sell(b)) { why("tears_down", "nothing left to buy there, its plot is needed", b->id, money(), 0, 0); say(b->name, b, 0, 0); g->sold_at = frame(); } return; }
    }
    for (i = 0; i < s->count; ++i) if (s->steps[i].kind == RETIRE && frame() >= s->steps[i].from && count_of(s->steps[i].what) > s->steps[i].many)
        for (Unit *b = 0; (b = next(b, OWN, BUILDING)) != 0;) if (same_text(b->name, s->steps[i].what) && finished(b) && sell(b)) { why("tears_down", "its time is over, its plot is needed", b->id, money(), 0, 0); say(what, b, 0, 0); g->sold_at = frame(); return; }
    if (farms <= fewest) return;
    for (i = 0; f->farms[i]; ++i) last = i;
    for (Unit *b = 0; (b = next(b, OWN, BUILDING)) != 0;) if (finished(b) && !making(b, 0) && distance(b, g->home_x, g->home_y) < NEAR_HOME && same_text(b->name, f->farms[last]) && (!worst || b->level < worst->level)) worst = b;
    if (worst && sell(worst)) { why("tears_down", "a farm too many, its plot is needed", worst->id, farms, money(), 0); say(what, worst, 0, 0); g->sold_at = frame(); }
}
static int step_build(General *g, const Faction *f, const Strategy *s, const Step *step) {
    int farm = is_one_of(step->what, f->farms), free, have = count_of(step->what);
    if (have >= wanted_of(s, step) || g->spent & bit_of(step->what)) return PASS_ON;    // it has done its work and made room
    Unit *plot = plot_for(g, step->what, farm, &free);
    if (farm && free <= still_wanted(f, s)) {                // the rest is for halls, healing and research. But something must earn
        int farms = 0;
        for (int i = 0; f->farms[i]; ++i) farms += count_of(f->farms[i]);
        if (farms) return PASS_ON;
    }
    if (plot) return spend(plot, step->what, farm ? "it earns" : "the plan needs it");
    if (!farm && !free) {                                    // some maps do not sell every house: then no plot is freed for it, again and again
        for (Unit *p = 0; (p = next(p, OWN, PLOT)) != 0;) if (sale(p, f->farms[0]) != NOT_SOLD_HERE) { g->spent |= bit_of(step->what); why("not_sold_on_this_map", step->what, 0, 0, 0, 0); return PASS_ON; }
        make_room(g, f, s, step->what);
    }
    return PASS_ON;
}

// ---- Men
static int train(const char *what, const char *because) {    // in the hall that is free first; -1: no hall can do it now
    Unit *best = 0;
    for (Unit *b = 0; (b = next(b, OWN, BUILDING)) != 0;) {
        if (!finished(b) || making(b, 1) || (making(b, 0) && progress(b) < 0.7f)) continue;
        int state = sale(b, what);
        if ((state == FOR_SALE || state == NO_MONEY) && (!best || (making(best, 0) && !making(b, 0)))) best = b;
    }
    if (!best) return -1;
    int before = money(), done = spend(best, what, because);
    if (frame() > OPENING && money() < before) mine()->spent_men += before - money();
    return done;
}
static int battalions(const Faction *f, int *have) {         // all of them, engines not counted; have[]: each breed with those in the making
    int n = 0;
    for (int i = 0; i < f->breed_count; ++i) { have[i] = count_breed(f, i) + in_making(f->breeds[i].name); if (!(f->breeds[i].role & R_ENGINE)) n += f->breeds[i].role & R_LONE ? (have[i] + 1) / 2 : have[i]; }
    return n;
}
// Every hall that makes this battalion is busy and gold piles up: another such hall, where a plot is free
static int one_more_hall(const General *g, const char *what) {
    enum { IDLE_GOLD = 1000, HALLS = 3 };
    const char *hall = 0;
    int free;
    if (money() < IDLE_GOLD || crowded()) return PASS_ON;
    for (Unit *b = 0; (b = next(b, OWN, BUILDING)) != 0 && !hall;) if (finished(b) && sale(b, what) != NOT_SOLD_HERE) hall = b->name;
    if (!hall || count_of(hall) >= HALLS) return PASS_ON;
    for (Unit *b = 0; (b = next(b, OWN, BUILDING)) != 0;) if (same_text(b->name, hall) && !finished(b)) return PASS_ON;       // one is going up
    Unit *plot = plot_for(g, hall, 0, &free);
    return plot ? spend(plot, hall, "gold is left and the halls are busy") : PASS_ON;
}
static int openers();                                        // goals.cpp
static int faces_castle() {                                  // does an enemy live behind walls? Start places are no secret
    float x, y, bx, by;
    const char *name;
    for (int i = 0; i < MOST_SITES && (name = site(i, &x, &y)) != 0; ++i) if (contains(name, "CastleFlag")) for (int p = 0; p < MOST_PLAYERS; ++p) if (is_enemy_player(p) && base_of(p, &bx, &by) && gap(x, y, bx, by) < 300) return 1;
    return 0;
}
enum { WITHOUT_LIMIT = 30 };                                 // the last MUSTER of a plan takes whatever gold is left
static int step_muster(General *g, const Faction *f, const Strategy *s, const Step *step, int pressed) {
    int have[MOST_BREEDS], order[MOST_BREEDS];
    int standing = battalions(f, have);
    // In front of a castle an army that fills the whole command limit stands before a wall for ever: it leaves room for the first two engines
    enum { ENGINE_ROOM = 45 };                               // its own and that of the men who leave the halls before it
    int want = 2 - openers(), makes_engines = 0;
    for (int e = 0; e < f->breed_count; ++e) makes_engines |= f->breeds[e].role & R_ENGINE;
    if (want > 0 && makes_engines && frame() > OPENING && command_points() + ENGINE_ROOM * want > command_point_limit() && faces_castle()) return PASS_ON;
    if (standing >= step->many) return PASS_ON;
    // Losses alone must not eat what is meant for research, heroes and engines: top players put half or more of their gold there from minute 5
    if (!pressed && step->many < WITHOUT_LIMIT && standing * 2 >= step->many && g->spent_men * 100 > s->men_share * g->spent_all) return PASS_ON;
    enum { IDLE_GOLD = 1200 };
    int missed = most_missed(g, f, s, have, order);
    for (int i = 0, tried = 0; i < (f->keeps_shares && money() <= IDLE_GOLD ? missed : f->breed_count); ++i) {
        if (s->shares[order[i]] == 0 || (crowded() && ++tried > 2)) continue;
        int done = train(f->breeds[order[i]].name, "missed most in the army");
        if (done >= 0) return done;
    }
    return one_more_hall(g, f->breeds[order[0]].name);
}
static int step_once(const Step *s, int hero) {
    if (in_making(s->what) || (hero && count_of(s->what))) return PASS_ON;
    for (Unit *b = 0; (b = next(b, OWN, BUILDING)) != 0;) {
        int state = finished(b) ? sale(b, s->what) : NOT_SOLD_HERE;
        if (state == HAVE_IT) return PASS_ON;
        if (state == FOR_SALE || state == NO_MONEY) return spend(b, s->what, hero ? "a hero of the plan" : "research of the plan");
    }
    return PASS_ON;                                          // nobody sells it yet
}
static int wants_partner(const Faction *f, const Unit *u) {  // it will be joined with another soon: an upgrade bought then serves both
    int a, b;
    if (breeds_in(f, u, &a, &b) != 1) return 0;
    for (int i = 0; i < f->breed_count; ++i) if (f->breeds[i].partner && (i == a || same_text(f->breeds[i].partner, f->breeds[a].name))) return 1;
    return 0;
}
static int step_equip(const Faction *f, const Step *s) {
    enum { WAITED = 900 /* then it goes without a partner */, WORTH_IT = 14 };      // tenths of its own price: for more than that one gets another battalion
    int have = 0;
    Unit *best = 0;
    for (Unit *u = 0; (u = next(u, OWN, BATTALION | MONSTER)) != 0;) {
        if (u->kind & SUMMONED) continue;
        int state = sale(u, s->what);
        if (state == NOT_SOLD_HERE) continue;
        if (state == HAVE_IT || has_upgrade(u, s->what) || making(u, 0)) { ++have; continue; }
        if ((state != FOR_SALE && state != NO_MONEY) || fitness(u) < 0.6f || price(u, s->what) * 10 > gold_of(u) * WORTH_IT || (wants_partner(f, u) && (!note(u)->v[N_BORN] || frame() - note(u)->v[N_BORN] < WAITED))) continue;
        if (!best || u->level > best->level || (u->level == best->level && u->men > best->men)) best = u;
    }
    return best && have < s->many ? spend(best, s->what, "for its best battalion") : PASS_ON;
}

// ---- Land: a flag of ours is turned into a farm or an outpost at once
static int buy_land(const Faction *f) {
    for (Unit *u = 0; (u = next(u, OWN, FLAG)) != 0;) {
        if (men_near(u->x, u->y, 200, ENEMY, ARMY)) continue;
        for (int i = 0; f->plot_buttons[i]; ++i) if (sale(u, f->plot_buttons[i]) == FOR_SALE && buy(u, f->plot_buttons[i])) { why("buys_a_farm", "its flag is ours", whole(u->x), whole(u->y), money(), 0); return 1; }
        int state = sale(u, f->post_button);
        if (state == FOR_SALE && buy(u, f->post_button)) { why("buys_an_outpost", "its flag is ours", whole(u->x), whole(u->y), money(), 0); return 1; }
    }
    return 0;
}
// A shut castle keeps an army out that is stronger than his: then engines cannot wait for their hour
static int engines_wanted(const General *g, int ours) {
    enum { LATELY = 600, STRONG = 2000 };
    return frame() > OPENING && g->walled && frame() - g->walled < LATELY && ours > STRONG && ours * 10 > his_army(g) * 13;
}
static int engine_step(const Faction *f, const Strategy *s, int i) {      // the engines, or the house that makes them, which stands before them in the plan
    if (s->steps[i].kind == BUILD) ++i;
    return i < s->count && s->steps[i].kind == TRAIN && f->breeds[breed_of(f, s->steps[i].what)].role & R_ENGINE;
}
// A farm that falls anyway is sold at the last moment: half of its price comes back
static void sell_the_lost(const Faction *f) {
    enum { BEATEN = 45 /* percent of its health left */, HELP = 400 };
    for (Unit *b = 0; (b = next(b, OWN, BUILDING)) != 0;) {
        int his = 0;
        if (b->health * 100 > BEATEN || !finished(b) || !(is_one_of(b->name, f->plot_houses) || is_one_of(b->name, f->farms))) continue;
        for (Unit *e = 0; (e = next(e, ENEMY, ARMY)) != 0;) if (e->target == b->id) his += gold_of(e);
        if (his && gold_about(b->x, b->y, HELP, OWN, 0) * 100 < his * LEAVES_AT && sell(b)) { why("sells_what_is_lost", b->name, b->id, whole(100 * b->health), his, money()); return; }
    }
}
static void economy(General *g, const Faction *f, const Strategy *s) {
    if (frame() % 50 < 5) say("purse", 0, money(), command_points());
    sell_the_lost(f);
    if (buy_land(f)) return;
    // The keep comes back for 1200 (general.cpp asks for it), and without it no house can be built: so that much is put aside, unless
    // they stand at it or nothing earns any more. More than that goes on into men
    enum { A_KEEP = 1200, A_BATTALION = 600 };
    if (g->keep_fell && money() < A_KEEP + A_BATTALION && men_near(g->home_x, g->home_y, 300, ENEMY, ARMY) <= 10) {
        int farms = 0;
        for (int i = 0; f->farms[i]; ++i) farms += count_of(f->farms[i]);
        for (int k = 0; f->plot_houses[k]; ++k) farms += count_of(f->plot_houses[k]);
        if (farms) return;
    }
    enum { LATELY = 300, SMALL = 2000 };
    int ours = gold_about(g->home_x, g->home_y, 1e6f, OWN, 0), breach = engines_wanted(g, ours), abreast = ours * 10 > his_army(g) * 8, alarmed = g->alarm && frame() - g->alarm < SOON;
    int pressed = g->alarm && frame() - g->alarm < LATELY && ours < SMALL && frame() > OPENING;     // they were at our houses a minute ago and we are few: men now, better ones later
    for (int i = 0; i < s->count; ++i) {
        const Step *step = &s->steps[i];
        int stop = PASS_ON;
        int engine = engine_step(f, s, i), opens = engine || (step->kind == HIRE && throws_stones(step->what));      // he fights as well, so he need not wait until we are his match
        if ((frame() < step->from && !(breach && opens) && !(alarmed && step->kind == FORTIFY)) || (engine && (!abreast || pressed)) || (pressed && step->kind == RESEARCH)) continue;
        switch (step->kind) {
        case BUILD: stop = step_build(g, f, s, step); break;
        case FORTIFY: stop = step_fortify(g, step); break;
        case TRAIN: { int b = breed_of(f, step->what); if (frame() > MIX_RULES && s->shares[b]) break;   // whoever has no share is never made good by the mix: engines, leaders, free men
            if (count_breed(f, b) + in_making(step->what) < step->many) stop = train(step->what, "the plan's opening"); break; }
        case MUSTER: stop = step_muster(g, f, s, step, pressed); break;
        case HIRE: stop = step_once(step, 1); break;
        case RESEARCH: stop = step_once(step, 0); break;
        case EQUIP: stop = step_equip(f, step);
        }
        if (stop == SAVE_FOR_IT) return;
    }
    // The plan is fulfilled and gold is left. In front of a shut castle more engines shorten the war
    enum { TOO_MUCH = 2500, ENGINES = 8 };
    if (breach && money() > TOO_MUCH) for (int e = 0; e < f->breed_count; ++e) if (f->breeds[e].role & R_ENGINE && count_breed(f, e) + in_making(f->breeds[e].name) < ENGINES) train(f->breeds[e].name, "gold is left, and his castle is shut");
}

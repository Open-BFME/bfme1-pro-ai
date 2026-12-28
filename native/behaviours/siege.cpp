// Catapults, Trebuchets and Ballistas go as one party with bodyguards, pikes if there are any. They choose a building, stand
// at full range of it on the side away from towers and gate, walk round the castle to get there, and all shoot the same
// thing. They wait at home until there are two of them and a guard, stop when the enemy in front is stronger than the
// friends there, and go back as soon as he comes for them.
enum { SIEGE_MOST = 12, SIEGE_GUARDS = 3, SIEGE_ESCORT = 7, SIEGE_STEP = 400, SIEGE_REACH = 420, SIEGE_TOO_NEAR = 160, SIEGE_ARMY = 3500 };
enum { S_TARGET, S_X, S_Y, S_WX, S_WY, S_BACK, S_SAID, S_SHUT, S_REST, S_SEEN, S_NO_WAY, S_HOME = 11, S_HP, S_DENTED, S_NO_USE };   // PlayerNote: target, its firing place, next waypoint, frame a retreat ends, last thing logged
struct SiegeParty { Unit *engine[SIEGE_MOST], *guard[SIEGE_ESCORT]; int engines, guards; float x, y; };

static int shoot_from_home();                                // and what they do when a crowd stands before our base
static int can_open();
static int house_known(int id, float *x, float *y);
static int push_place(float *x, float *y);                   // general.cpp: where the general's army goes, with engines behind it
static int siege_engine(const Unit *u) { return !named(u, "Wall") && (named(u, "Catapult") || named(u, "Trebuchet") || named(u, "Ballista")); }
static int siege_pike(const Unit *u) { return u->kind & PIKE || named(u, "Easterling") || named(u, "Haradrim"); }
static float siege_strength(float x, float y, float radius, int sides) {     // hit points of the troops there; riders count double, they are what engines die of
    float s = 0;
    for (Unit *u = 0; (u = next(u, sides, TROOPS | HERO)) != 0;) if (distance(u, x, y) < radius) s += u->kind & CAVALRY ? 2 * u->hp : u->hp;
    return s;
}
static int siege_worth(const Unit *b, int shut) {
    static const struct { const char *part; int worth; } LIST_OF[] = {
        {"Lair", 0}, {"Floor", 0}, {"Flag", 0}, {"Bridge", 0}, {"Upgrade", 0}, {"Elevator", 0}, {"Foundation", 0}, {"SentryTower", 100}, {"BattleTower", 100}, {"Gate", 0}, {"Door", 0},
        {"CastleWall", -1}, {"CastleCorn", -1}, {"CastleAngl", -1}, {"CastleBend", -1}, {"CastleTow", -1}, {"BaseKeep", 70}, {"CampKeep", 70}, {"Pit", 80}, {"Barracks", 80}, {"Range", 80},
        {"Cage", 80}, {"Stable", 80}, {"Palace", 80}, {"Pen", 80}, {"Works", 80}, {"Workshop", 80}};
    for (int i = 0; i < sizeof(LIST_OF) / sizeof(LIST_OF[0]); ++i)
        if (named(b, LIST_OF[i].part)) return LIST_OF[i].worth < 0 ? (shut ? 75 : 0) : LIST_OF[i].worth + (LIST_OF[i].worth && b->hp < 1000 ? 30 : 0);
    return b->hp < 1000 ? 80 : 50;
}
static int siege_enemy_base(float x, float y, float *bx, float *by) {        // the place a human ally wants attacked, or the enemy citadel nearest to here
    if (attack_wished(bx, by) || (ruled() && push_place(bx, by))) return 1;
    int friends = 1 << me(), found = 0;
    float least = 0, kx, ky;
    for (Unit *u = 0; (u = next(u, FRIEND, ARMY | BUILDING | WORKER)) != 0;) friends |= 1 << u->player;
    for (int p = 0; p < 16; ++p) {
        if (friends >> p & 1 || !base_of(p, &kx, &ky)) continue;
        float d = (kx - x) * (kx - x) + (ky - y) * (ky - y);
        if (!found || d < least) { found = 1; least = d; *bx = kx; *by = ky; }
    }
    return found;
}
// The best of 16 places round (tx, ty) from which it is in range; 0 when no engine can get to any
static int siege_place(const Unit *engine, float x, float y, float tx, float ty, int target, float *px, float *py) {
    static const float C[16] = {1, .924f, .707f, .383f, 0, -.383f, -.707f, -.924f, -1, -.924f, -.707f, -.383f, 0, .383f, .707f, .924f};
    float least = 1e9f;
    for (int i = 0; i < 16; ++i) {
        float ax = tx + (SIEGE_REACH - 30) * C[i], ay = ty + (SIEGE_REACH - 30) * C[(i + 12) % 16];
        if (!reachable(engine, ax, ay)) continue;
        float cost = root((ax - x) * (ax - x) + (ay - y) * (ay - y));
        for (Unit *b = 0; (b = next(b, ENEMY, BUILDING)) != 0;) {
            if (b->id == target) continue;
            float d = distance(b, ax, ay);
            if (d < 380 && (named(b, "SentryTower") || named(b, "BattleTower"))) cost += 500;
            else if (d < 330 && named(b, "Gate")) cost += 300;
            else if (d < 130) cost += 150;                   // no wish to stand between his houses
        }
        if (cost < least) { least = cost; *px = ax; *py = ay; }
    }
    return least < 1e9f;
}
static void siege_gather(SiegeParty *s, int winning) {
    Unit *u, *lead = 0;
    float ex, ey, bx, by, least = 0;
    s->engines = s->guards = 0; s->x = s->y = 0;
    if (!base_of(me(), &bx, &by)) { bx = by = 0; }
    int enemy = siege_enemy_base(bx, by, &ex, &ey);
    for (u = 0; (u = next(u, OWN, SIEGE)) != 0;) {           // the foremost engine leads; the others within 700 are the party
        if (!siege_engine(u) || u->inside) continue;
        float d = enemy ? distance(u, ex, ey) : 0;
        if (men_near(u->x, u->y, 700, OWN, SIEGE) < 2) d += 100000;
        if (lead == 0 || d < least) { lead = u; least = d; }
    }
    if (lead == 0) return;
    for (u = 0; (u = next(u, OWN, SIEGE)) != 0;) if (siege_engine(u) && !u->inside && distance(u, lead) < 700 && s->engines < SIEGE_MOST && claim(u, 3)) { s->engine[s->engines++] = u; s->x += u->x; s->y += u->y; }
    if (s->engines == 0) return;
    s->x /= s->engines; s->y /= s->engines;
    PlayerNote *p = player_note();
    for (u = 0; (u = next(u, OWN, SIEGE)) != 0;) {           // the others wait at home until they are two, then follow
        if (!siege_engine(u) || u->inside || distance(u, lead) < 700 || !claim(u, 3)) continue;
        if (p->v[S_X] && (winning || (s->engines > 1 && (men_near(u->x, u->y, 300, OWN, SIEGE) > 1 || distance(u, lead) < 1200)))) move(u, (float)p->v[S_X], (float)p->v[S_Y]);
        else if (distance(u, bx, by) > 900 && bx != 0) move(u, bx, by);
    }
    // Three guards beside the engines, pikes before others, and in front of them up to four battalions of any sort on foot
    int want = s->engines < 2 && !ruled() ? 0 : 2 + s->engines, most = ruled() ? SIEGE_GUARDS : SIEGE_ESCORT;     // a general's army covers the engines itself
    if (want > most) want = most;
    while (s->guards < want) {
        Unit *best = 0;
        float cost = 0;
        int beside = s->guards < SIEGE_GUARDS;
        for (u = 0; (u = next(u, OWN, INFANTRY)) != 0;) {
            if (!(u->kind & BATTALION) || u->kind & (SUMMONED | CAVALRY) || (beside && u->kind & ARCHER && !siege_pike(u)) || u->inside || u->men * 3 < u->full) continue;
            int taken = note(u)->v[1] == frame(), serving = note(u)->v[0];      // something more important has it, or it is chosen already
            float d = distance(u, s->x, s->y) + (beside && !siege_pike(u) ? 500 : 0) - (serving ? 600 : u->fighting ? -400 : 0);
            if (taken || d > 2000) continue;
            if (best == 0 || d < cost) { best = u; cost = d; }
        }
        if (best == 0) break;
        note(best)->v[1] = frame();
        if (!claim(best, 3)) { note(best)->v[0] = 0; continue; }
        note(best)->v[0] = 1; s->guard[s->guards++] = best;
    }
    for (u = 0; (u = next(u, OWN, BATTALION)) != 0;) if (note(u)->v[0]) {
        int kept = 0;
        for (int i = 0; i < s->guards; ++i) if (s->guard[i] == u) kept = 1;
        if (!kept) { note(u)->v[0] = 0; release(u); }
    }
}
static void siege_say(const char *what, SiegeParty *s, int code, int a) {    // once per change
    PlayerNote *p = player_note();
    if (p->v[S_SAID] == code) return;
    p->v[S_SAID] = code; say(what, s->engine[0], s->engines * 10 + s->guards, a);
}
// Everybody to (x, y), the guards ahead of it on the side of (fx, fy)
static void siege_walk(SiegeParty *s, float x, float y, float fx, float fy, int halt) {
    float dx = fx - x, dy = fy - y, l = root(dx * dx + dy * dy);
    if (l < 1) { dx = 1; dy = 0; l = 1; }
    dx /= l; dy /= l;
    if (ruled()) for (int j = 0; j < s->guards; ++j) {       // his army is about: the guards stand together before the engines, for one order instead of three each
        Unit *g = s->guard[j];
        float gx = x + dx * 110, gy = y + dy * 110;
        if (distance(g, gx, gy) > 170) attack_move(g, gx, gy); else if (!g->fighting) guard(g, gx, gy);
    } else for (int i = 0; i < s->guards; ++i) {
        static const float SIDE[SIEGE_ESCORT] = {0, 90, -90, 60, -60, 150, -150}, AHEAD[SIEGE_ESCORT] = {100, 50, 50, 200, 200, 160, 160};
        float side = SIDE[i], ahead = AHEAD[i];
        Unit *g = s->guard[i];
        float gx = x + dx * ahead - dy * side, gy = y + dy * ahead + dx * side;
        if (i >= SIEGE_GUARDS) { attack_move(g, gx, gy); continue; }
        int there = distance(g, gx, gy) < 110;
        Unit *e = nearest(g->x, g->y, there ? 700.0f : 180.0f, ENEMY, ARMY);
        if (siege_pike(g) && g->formation >= 0) set_formation(g, (there || e) && e ? 1 : 0);
        if (there || (e && distance(e, g) < 120)) guard(g, g->x, g->y); else move(g, gx, gy);
    }
    if (halt) return;
    for (int k = 0; k < s->engines; ++k) {
        float side = 45.0f * (k - (s->engines - 1) * 0.5f);
        move(s->engine[k], x - dy * side, y + dx * side);
    }
}
// The engines go back and the guards take on whoever is after them
static void siege_back(SiegeParty *s, float x, float y) {
    for (int i = 0; i < s->guards; ++i) {
        Unit *g = s->guard[i], *e = nearest(g->x, g->y, 250, ENEMY, TROOPS | HERO);
        if (e) attack(g, e); else move(g, x, y);
    }
    for (int k = 0; k < s->engines; ++k) move(s->engine[k], x + 40 * (k & 3), y + 40 * (k >> 2));
}
static void siege() {
    SiegeParty s;
    PlayerNote *p = player_note();
    int i;
    if (ruled() && shoot_from_home()) return;
    if (frame() < p->v[S_REST]) return;
    // The enemy is beaten when all the troops seen of him lately are a third of ours: then speed counts, and a pair goes without waiting for guards or the army
    float seen = siege_strength(0, 0, 1e6f, ENEMY), before = p->v[S_SEEN] * 0.995f;
    p->v[S_SEEN] = whole(seen > before ? seen : before);
    int winning = frame() > 3000 && siege_strength(0, 0, 1e6f, OWN) > 3.0f * p->v[S_SEEN];
    float hx, hy, ex, ey;
    int wished = attack_wished(&ex, &ey);
    if (ruled() && !wished && base_of(me(), &hx, &hy) && !push_place(&ex, &ey)) {      // alone they are lost on the way: at home, or where they are if soldiers are with them, they wait for a push
        for (Unit *u = 0; (u = next(u, OWN, SIEGE)) != 0;) if (siege_engine(u) && !u->inside && distance(u, hx, hy) > 700 && men_near(u->x, u->y, 500, FRIEND, TROOPS) < 15 && claim(u, 3)) move(u, hx, hy);
        return;
    }
    siege_gather(&s, winning || wished);
    if (s.engines == 0) return;
    int home = base_of(me(), &hx, &hy), enemy = siege_enemy_base(s.x, s.y, &ex, &ey);
    if (frame() < p->v[S_BACK]) { siege_back(&s, (float)p->v[S_WX], (float)p->v[S_WY]); return; }
    float foes = siege_strength(s.x, s.y, 450, ENEMY), friends = siege_strength(s.x, s.y, 450, FRIEND);
    if ((s.engines < 2 && !wished && !(ruled() && can_open())) || (!winning && s.guards == 0 && friends < 1500)) {     // they wait for each other and for a guard
        siege_say("waits", &s, 1, 0);
        for (i = 0; i < s.engines; ++i) {
            Unit *u = s.engine[i], *e = nearest(u->x, u->y, u->range, ENEMY, ARMY | BUILDING);
            if (home && distance(u, hx, hy) > 700 && foes >= friends) move(u, hx, hy);
            else if (e && (!(e->kind & BUILDING) || siege_worth(e, 0) > 0)) attack(u, e);
        }
        return;
    }
    // in danger?
    Unit *close = 0, *u;
    for (u = 0; (u = next(u, ENEMY, TROOPS | HERO)) != 0;) if (!(u->kind & (ARCHER | FLYER)) && distance(u, s.x, s.y) < (u->kind & (CAVALRY | HERO) ? 280 : 160)) { close = u; break; }
    int beaten = foes > friends * 1.3f;
    if ((beaten || (close && foes > friends * 0.8f)) && home) {
        Unit *near_ = close ? close : nearest(s.x, s.y, 450, ENEMY, TROOPS | HERO);
        float dx = hx - s.x, dy = hy - s.y, l = root(dx * dx + dy * dy);
        if (near_ && l > 300) {
            float ax = s.x - near_->x, ay = s.y - near_->y, m = root(ax * ax + ay * ay) + 1;
            dx = dx / l + ax / m; dy = dy / l + ay / m; l = root(dx * dx + dy * dy) + 0.01f;
            float far_ = beaten ? 350.0f : 160.0f, wx = s.x + dx / l * far_, wy = s.y + dy / l * far_;
            if (!reachable(s.engine[0], wx, wy)) { wx = hx; wy = hy; }
            p->v[S_WX] = whole(wx); p->v[S_WY] = whole(wy); p->v[S_BACK] = frame() + (beaten ? 40 : 20);
            siege_say(beaten ? "retreats" : "steps_back", &s, 1000 + frame(), whole(100 * foes / (friends + 1)));
            siege_back(&s, wx, wy);
            return;
        }
    }
    // the target
    Unit *t = unit(p->v[S_TARGET]), *best = 0;
    float kx = 0, ky = 0;
    int kept = t == 0 && ruled() && p->v[S_TARGET] && house_known(p->v[S_TARGET], &kx, &ky);     // out of sight is not razed
    if (kept && (s.x - p->v[S_X]) * (s.x - p->v[S_X]) + (s.y - p->v[S_Y]) * (s.y - p->v[S_Y]) < 80 * 80) { p->v[S_NO_WAY] = p->v[S_TARGET]; kept = p->v[S_TARGET] = 0; }     // they stand where they wanted to shoot from and see nothing
    if (p->v[S_TARGET] && t == 0 && !kept) { say("razed", s.engine[0], p->v[S_TARGET], s.engines); p->v[S_TARGET] = 0; }
    int shut = enemy;                                        // the citadel itself is no place to stand, so ask for the ground round it
    for (i = 0; i < 4 && shut; ++i) shut = !reachable(s.engine[0], ex + (i < 2 ? 170 - 340 * i : 0), ey + (i < 2 ? 0 : 850 - 340 * i));
    if (shut != p->v[S_SHUT]) { p->v[S_SHUT] = shut; say(shut ? "castle_shut" : "castle_open", s.engine[0], whole(distance(s.engine[0], ex, ey)), 0); }
    float most = -1e9f, px = 0, py = 0;
    for (Unit *b = 0; (b = next(b, ENEMY, BUILDING | SIEGE)) != 0;) {
        int worth = b->kind & SIEGE ? 120 : siege_worth(b, shut);
        if (worth <= 0 || b->id == p->v[S_NO_WAY] || (p->v[S_NO_USE] && b->id == p->v[S_NO_USE])) continue;
        if (men_near(b->x, b->y, 90, FRIEND, TROOPS) > 4) worth -= 30;        // the shot would land among them
        float d = distance(b, s.x, s.y), walk = d > SIEGE_REACH ? d - SIEGE_REACH : 0;
        if (b->kind & SIEGE && walk > 100) continue;
        if (ruled() && walk > (kept ? 0 : 150) && (kept || distance(b, ex, ey) > 1300)) continue;     // they serve the push and stay with a target they have begun with
        float score = worth - walk * 0.1f + (b == t ? 25 : 0);
        if (score > most) { most = score; best = b; }
    }
    if (most < 90) for (u = 0; (u = next(u, ENEMY, INFANTRY)) != 0;) {        // a crowd that stands still, if nothing better is in reach
        float d = distance(u, s.x, s.y);
        if (d > SIEGE_REACH - 30 + (u == t ? 40 : 0) || d < 200 || men_near(u->x, u->y, 45, ENEMY, INFANTRY) < (u == t ? 6 : 12) || men_near(u->x, u->y, 70, FRIEND, ARMY)) continue;
        if (u == t) { best = u; break; }
        if (u->order != MOVING) best = u;
    }
    if (best && best != t) {
        float d = distance(best, s.x, s.y);
        if (d < SIEGE_REACH - 10 && d > SIEGE_TOO_NEAR) { px = s.x; py = s.y; }
        else if (!siege_place(s.engine[0], s.x, s.y, best->x, best->y, best->id, &px, &py)) { p->v[S_NO_WAY] = best->id; return; }
        p->v[S_HP] = 0; p->v[S_TARGET] = best->id; p->v[S_X] = whole(px); p->v[S_Y] = whole(py); p->v[S_WX] = 0; say(best->name, s.engine[0], whole(distance(best, s.x, s.y)), s.engines * 10 + s.guards);
    }
    t = best;
    if (t == 0 && !kept) {                                   // nothing in sight: towards his base
        if (!enemy) { for (i = 0; i < s.engines; ++i) release(s.engine[i]); p->v[S_REST] = frame() + 150; return; }   // the scripts search the map for the rest
        float dx = s.x - ex, dy = s.y - ey, l = root(dx * dx + dy * dy) + 1;
        if (l < 700) return;
        p->v[S_X] = whole(ex + dx / l * 650); p->v[S_Y] = whole(ey + dy / l * 650);
    }
    float x = (float)p->v[S_X], y = (float)p->v[S_Y], fx = t ? t->x : kept ? kx : ex, fy = t ? t->y : kept ? ky : ey;
    float dx = x - s.x, dy = y - s.y, left = root(dx * dx + dy * dy);
    if (t) {
        int in_range = 0, slack = ruled() && p->v[S_SAID] == 2 ? 100 : 25;       // once they fire they do not walk again for a few steps: that costs three orders a second
        for (i = 0; i < s.engines; ++i) { float d = distance(s.engine[i], t); if (d < s.engine[i]->range + slack && d > SIEGE_TOO_NEAR) ++in_range; }
        if (in_range) {                                      // once one can shoot, the last ones close up by themselves
            enum { NO_DENT = 250 };                          // shots that fall short, or a house mended faster than they strike: another target (the last two are kept in mind)
            if (ruled() && (best != unit(p->v[S_TARGET]) || whole(t->hp) < p->v[S_HP] - 50 || p->v[S_HP] == 0)) { p->v[S_HP] = whole(t->hp); p->v[S_DENTED] = frame(); }
            if (ruled() && frame() - p->v[S_DENTED] > NO_DENT) { say("no_dent", s.engine[0], t->id, whole(t->hp)); p->v[S_NO_USE] = p->v[S_NO_WAY]; p->v[S_NO_WAY] = t->id; p->v[S_TARGET] = p->v[S_HP] = 0; return; }
            for (i = 0; i < s.engines; ++i) attack(s.engine[i], t);
            siege_say("fires", &s, 2, whole(t->hp));
            // the guards' places hang on the firing place, not on the engines, which still shuffle: fewer orders
            siege_walk(&s, left < 150 ? x : s.x, left < 150 ? y : s.y, fx, fy, 1);
            return;
        }
    }
    // the way there, in steps, so that guards and engines stay together
    float wx = (float)p->v[S_WX], wy = (float)p->v[S_WY], tx = wx - s.x, ty = wy - s.y;
    if (p->v[S_WX] == 0 || tx * tx + ty * ty < 70 * 70 || tx * tx + ty * ty > 600 * 600) {
        wx = x; wy = y;
        if (left > SIEGE_STEP) {
            wx = s.x + dx / left * SIEGE_STEP; wy = s.y + dy / left * SIEGE_STEP;
            if (enemy) {                                     // round the castle, not past its gate
                float ax = s.x - ex, ay = s.y - ey, bx = x - ex, by = y - ey, a = root(ax * ax + ay * ay) + 1, b = root(bx * bx + by * by) + 1;
                if (a < 1100 && (ax * bx + ay * by) / (a * b) < 0.7f) {
                    float turn = ax * by - ay * bx > 0 ? 0.42f : -0.42f, r = a > 850 ? a : 850.0f;     // 25 degrees
                    wx = ex + (ax * 0.906f - ay * turn) / a * r; wy = ey + (ay * 0.906f + ax * turn) / a * r;
                }
            }
            if (!reachable(s.engine[0], wx, wy)) { wx = x; wy = y; }
        }
        // is it ours to walk on?
        float there = siege_strength(wx, wy, 800, ENEMY), ours = siege_strength(wx, wy, 600, FRIEND);
        if (friends > ours) ours = friends;
        int alone = enemy && !winning && siege_strength(s.x, s.y, 900, FRIEND) < SIEGE_ARMY && (wx - ex) * (wx - ex) + (wy - ey) * (wy - ey) < 1000.0f * 1000.0f;
        if (there > ours || alone) { siege_say(alone ? "waits_for_army" : "holds", &s, 3 + 2 * alone, whole(100 * there / (ours + 1))); siege_walk(&s, s.x, s.y, fx, fy, 1); for (i = 0; i < s.engines; ++i) if (!s.engine[i]->fighting) stop(s.engine[i]); return; }
        p->v[S_WX] = whole(wx); p->v[S_WY] = whole(wy);
        siege_say(winning ? "walks_winning" : "walks", &s, 4 + 2 * winning, whole(left));
    }
    siege_walk(&s, wx, wy, fx, fy, 0);
}

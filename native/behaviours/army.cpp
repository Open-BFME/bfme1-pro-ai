// What the whole force does. The scripts say when a push starts (they put battalions into the teams "AI Attack ..."); from
// there on the troops walk, fight and fall back as one body instead of one team each on a route of its own.
//
// A body is all battalions with the same number in their note. FRONT is the army in the field, SECOND the next push on its
// way to it, FORMING gathers in front of the base. A body walks at the pace of its slowest foot soldiers, closes up before
// it meets the enemy, and fights only when it is strong enough; else it steps back to the nearest friendly place until
// the enemy is gone or help has come.
enum { NOBODY, FRONT, SECOND, FORMING };
enum { MARCH, CLOSE_UP, FIGHT, STEP_BACK, HOLD_ON };
enum { PUSH, DEFEND, COUNTER_ATTACK, BEACON, BEACON_ATTACK };
enum { SIGHT = 700, TOGETHER = 450, CLOSED = 300, FEW = 6, ENOUGH = 30, REACH = 1900, GATHER = 350 };
enum { P_MODE, P_SINCE, P_X, P_Y, P_SECOND = 4, P_FORMING = 8, P_THREAT, P_THREAT_AT, P_COUNTER_UNTIL, P_GOAL, P_CALLED, P_WAIT };   // PlayerNote; the first four for each body

enum { N_BODY, N_GUARDS, N_FOLLOWED, N_PLACE };              // Note: which body, the phase it was told to stand guard in, when it was last sent after the others, its place in the march:
enum { IN_LINE, AHEAD, STRAGGLER };

struct Spot { float x, y; int found; };                      // `found`: how many soldiers' worth stand there
static int begins(const char *s, const char *with) { while (*with) if (*s++ != *with++) return 0; return 1; }
static int holds(const char *s, const char *part) { for (; *s; ++s) if (begins(s, part)) return 1; return 0; }
// Foot soldiers without a battalion are still walking out of their barracks to form one
static int soldier(const Unit *u) { return (u->kind & (BATTALION | MONSTER) || named(u, "Beserker")) && !(u->kind & SUMMONED) && !u->inside; }
static int sent(const Unit *u) { return begins(u->team, "AI Attack") && !holds(u->team, "Artillery"); }
static int waiting(const Unit *u) {                          // at home for the next push
    static const char *const TEAMS[] = {"NX Combined", "NX Troll Band", "NX Well Foot", "NX Well Riders", "Attack -", "Defend -", "Defense -", "Patrol Team"};
    if (holds(u->team, "Mine") || holds(u->team, "Ram") || holds(u->team, "Artillery")) return 0;
    for (int i = 0; i < sizeof(TEAMS) / sizeof(TEAMS[0]); ++i) if (begins(u->team, TEAMS[i])) return 1;
    return 0;
}
static float gap(float ax, float ay, float bx, float by) { return root((ax - bx) * (ax - bx) + (ay - by) * (ay - by)); }
static int weight(const Unit *u) { return u->kind & BATTALION ? u->kind & CAVALRY ? 2 * u->men : u->men : 8; }   // in foot soldiers
static int body_of(const Unit *u) { return note(u)->v[N_BODY]; }

// How the fight at a spot would end, from everybody's hit points and the ini's weapon and armour tables: each side's
// hit points times what it does to the other, ours over theirs. 1 is an even fight. Towers strike but cannot be beaten in it.
static float worth(const Unit *u) { return u->kind & MONSTER ? 4.0f : u->kind & HERO ? 2.0f : u->kind & SIEGE ? 0.0f : 1.0f; }   // a troll's blow hits several
static int leads(const Unit *u) {
    static const char *const LEADERS[] = {"Drummer", "WitchKing", "Gothmog", "Boromir", "Faramir", "Gandalf", "Aragorn", "Theoden", "Eomer", "Saruman", "Lurtz"};
    for (int i = 0; i < sizeof(LEADERS) / sizeof(LEADERS[0]); ++i) if (named(u, LEADERS[i])) return 1;
    return 0;
}
static float odds(float ox, float oy, float ex, float ey) {
    enum { SORTS = 30, AROUND = 600 };                       // units of one name count as one sort: the tables are asked once for each pair
    struct Sort { Unit *u; float men, hp; } sort[2][SORTS];
    int n[2] = {0, 0}, leaders[2] = {0, 0}, s, i, k;
    float hp[2] = {0, 0}, blow[2] = {0, 0};
    for (Unit *u = 0; (u = next(u, FRIEND | ENEMY, ARMY | BUILDING)) != 0;) {
        s = u->side == ENEMY;
        if (distance(u, ex, ey) > AROUND && (s || distance(u, ox, oy) > AROUND)) continue;
        for (i = 0; i < n[s] && !same_text(sort[s][i].u->name, u->name); ++i) {}
        if (i == SORTS) continue;
        if (i == n[s]) { ++n[s]; sort[s][i].u = u; sort[s][i].men = sort[s][i].hp = 0; }
        sort[s][i].men += u->men * worth(u);
        if (!(u->kind & BUILDING)) { sort[s][i].hp += u->hp; hp[s] += u->hp; }
        if (leads(u) && u->order != ATTACKING && leaders[s] < 2) ++leaders[s];
    }
    if (hp[1] <= 0) return 100;
    for (s = 0; s < 2; ++s) {
        for (i = 0; i < n[s]; ++i) for (k = 0; k < n[!s]; ++k)
            if (sort[!s][k].hp > 0) blow[s] += damage(sort[s][i].u, sort[!s][k].u) * sort[s][i].men * sort[!s][k].hp / hp[!s];
        blow[s] *= 1 + 0.25f * leaders[s];
    }
    return blow[1] <= 0 ? 100 : hp[0] * blow[0] / (hp[1] * blow[1]);
}

// The thickest part of a body
static Spot centre_of(int body) {
    Spot c = {0, 0, 0};
    Unit *u, *o, *best = 0;
    int most = 0;
    for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) {
        if (body_of(u) != body) continue;
        int men = 0;
        for (o = 0; (o = next(o, OWN, TROOPS)) != 0;) if (body_of(o) == body && distance(u, o) < TOGETHER) men += weight(o);
        if (men > most) { most = men; best = u; }
    }
    if (best == 0) return c;
    for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) if (body_of(u) == body && distance(u, best) < TOGETHER) { int w = weight(u); c.x += u->x * w; c.y += u->y * w; c.found += w; }
    c.x /= c.found; c.y /= c.found;
    return c;
}
// Walls, floors and gates are no targets: soldiers would hack at them for minutes
static int worth_razing(const Unit *b) { return !named(b, "Castle") && !named(b, "Floor") || named(b, "BaseKeep"); }
static Unit *house_near(float x, float y, float radius) {
    Unit *best = 0;
    for (Unit *b = 0; (b = next(b, ENEMY, BUILDING)) != 0;) if (worth_razing(b) && distance(b, x, y) < radius) { best = b; radius = distance(b, x, y); }
    return best;
}
// The enemies nearest to a spot, and where the middle of them is
static Spot foes_near(float x, float y, float radius) {
    Spot s = {0, 0, 0};
    Unit *first = nearest(x, y, radius, ENEMY, TROOPS | HERO);
    if (first == 0) return s;
    for (Unit *e = 0; (e = next(e, ENEMY, TROOPS | HERO)) != 0;) if (distance(e, first) < 350 && !named(e, "EyeOfSauron")) { int w = weight(e); s.x += e->x * w; s.y += e->y * w; s.found += w; }
    if (s.found) { s.x /= s.found; s.y /= s.found; }
    return s;
}
static int is_enemy_player(int player) {
    float x, y;
    if (player == me() || !base_of(player, &x, &y)) return 0;
    for (Unit *a = 0; (a = next(a, ALLY, ARMY | WORKER | BUILDING)) != 0;) if (a->player == player) return 0;
    return 1;
}
// All allies pick the same enemy, because everybody knows where the bases are: the one nearest to all of them together.
// An army that is already at another one's base stays there.
static int enemy_base(const Spot *army, float *x, float *y) {
    float least = 0;
    int best = -1, e, f;
    for (e = 0; e < 16; ++e) {
        float ex, ey, fx, fy, sum = 0;
        if (!is_enemy_player(e)) continue;
        base_of(e, &ex, &ey);
        for (f = 0; f < 16; ++f) if (base_of(f, &fx, &fy) && !is_enemy_player(f)) sum += gap(ex, ey, fx, fy);
        if (army->found && gap(ex, ey, army->x, army->y) < 1600) sum = 0;
        if (best < 0 || sum < least) { best = e; least = sum; *x = ex; *y = ey; }
    }
    return best >= 0;
}
// The nearest friendly place that does not lie on the enemy's side
static Spot shelter(const Spot *c, const Spot *foe) {
    Spot s = {c->x, c->y, 0};
    float least = 0;
    for (Unit *b = 0; (b = next(b, FRIEND, BUILDING)) != 0;) {
        float bx, by, d = distance(b, c->x, c->y);
        if (!(b->kind & HEALER) && !(base_of(b->player, &bx, &by) && distance(b, bx, by) < 10)) continue;
        if (distance(b, foe->x, foe->y) < d + 100 && d > TOGETHER) continue;
        if (s.found == 0 || d < least) { least = d; s.x = b->x; s.y = b->y; s.found = 1; }
    }
    return s;
}
static void change(int *b, int mode, int body, const Spot *c, float strength) {
    static const char *const NAMES[] = {"march", "close_up", "fight", "step_back", "hold_on"};
    if (b[P_MODE] == mode && b[P_SINCE]) return;
    b[P_MODE] = mode; b[P_SINCE] = frame();
    say(NAMES[mode], nearest(c->x, c->y, 500, OWN, TROOPS), body * 10000 + c->found, strength > 99 ? 9999 : whole(strength * 100));
}
// One second of one body's life. `brave`: how bad the odds may be; a base under attack and a human's wish are worth more than a push.
// `more`: soldiers on their way to it; it waits for them outside the enemy's reach. `hurry`: somebody waits for them, so they
// deal with a few enemies in passing instead of stopping to close up.
static void lead(int body, float gx, float gy, float brave, int more, int hurry) {
    int *b = &player_note()->v[body == SECOND ? P_SECOND : 0], total = 0, close = 0, closed;
    Unit *u, *head = 0;
    Spot c = centre_of(body), foe, back = {0, 0, 0};
    float slow = 0, rear = 0, ahead = 0, strength = 0, d;
    if (c.found == 0) { b[P_SINCE] = 0; return; }
    foe = foes_near(c.x, c.y, SIGHT);
    for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) {
        if (body_of(u) != body) continue;
        d = distance(u, c.x, c.y);
        if (d > 1500) continue;                              // too far away to wait for
        total += weight(u);
        if (d < CLOSED) close += weight(u);
        if (d < TOGETHER && (slow == 0 || u->speed < slow) && u->speed > 25) slow = u->speed;
    }
    if (slow == 0) slow = 44;
    closed = close * 10 >= total * 7;
    for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) {
        if (body_of(u) != body || distance(u, c.x, c.y) > TOGETHER || u->speed > slow * 1.3f) continue;
        d = distance(u, gx, gy);
        if (d > rear) rear = d;
        if (head == 0 || d < ahead) { ahead = d; head = u; }
    }
    if (foe.found >= FEW) strength = odds(c.x, c.y, foe.x, foe.y);
    float to_foe = foe.found ? gap(c.x, c.y, foe.x, foe.y) : 9999;
    hurry = hurry && (foe.found < FEW || (strength > 4 && to_foe > 150));
    if (hurry) foe.found = 0;
    int age = (frame() - b[P_SINCE]) / 5;
    if (b[P_SINCE] == 0) change(b, MARCH, body, &c, 0);
    if (foe.found < FEW) {
        if (b[P_MODE] == CLOSE_UP || b[P_MODE] == FIGHT) change(b, MARCH, body, &c, 0);
        if (b[P_MODE] == HOLD_ON && age > 30) change(b, MARCH, body, &c, 0);
        if (b[P_MODE] == STEP_BACK && age > 5) change(b, HOLD_ON, body, &c, 0);
    } else back = shelter(&c, &foe);
    int go_back = back.found && strength < brave && gap(c.x, c.y, back.x, back.y) > (b[P_MODE] == STEP_BACK ? 250 : 600);   // caught between the enemy and home they fight
    if (foe.found >= FEW) switch (b[P_MODE]) {
    case MARCH: change(b, go_back && to_foe > 250 ? STEP_BACK : CLOSE_UP, body, &c, strength); break;
    case CLOSE_UP: if (go_back && to_foe > 250) change(b, STEP_BACK, body, &c, strength); else if (closed || age > 10 || to_foe < 350) change(b, FIGHT, body, &c, strength); break;
    case FIGHT: if (go_back && strength < brave * 0.4f && age > 5) change(b, STEP_BACK, body, &c, strength); break;
    case STEP_BACK: case HOLD_ON:
        if (strength > brave * 1.5f || (to_foe < 250 && !go_back)) change(b, FIGHT, body, &c, strength);
        else change(b, go_back ? STEP_BACK : HOLD_ON, body, &c, strength);
        break;
    }
    int *wait = &player_note()->v[P_WAIT], waits = 0;
    if (body == FRONT) {
        d = gap(c.x, c.y, gx, gy);
        if (more * 3 < c.found) *wait = 0;
        else if (d > 900 && d < 1500 && b[P_MODE] == MARCH) {
            if (*wait == 0) { *wait = frame(); say("waits_for_more", 0, c.found, more); }
            waits = frame() - *wait < 225;
        }
    }
    int fresh = b[P_SINCE] == frame();
    age = (frame() - b[P_SINCE]) / 5;
    if (b[P_MODE] == FIGHT && (fresh || gap((float)b[P_X], (float)b[P_Y], foe.x, foe.y) > 200)) { b[P_X] = whole(foe.x); b[P_Y] = whole(foe.y); }
    // nobody left to fight at the goal: tear it down
    Unit *house = b[P_MODE] == MARCH && gap(c.x, c.y, gx, gy) < 900 ? house_near(c.x, c.y, 900) : 0;
    for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) {
        if (body_of(u) != body || !claim(u, 3)) continue;
        Note *n = note(u);
        d = distance(u, c.x, c.y);
        switch (b[P_MODE]) {
        case FIGHT:                                          // the slow ones start first, so that all strike together; pure archers two seconds late, to stand behind
            d = distance(u, (float)b[P_X], (float)b[P_Y]);
            if ((u->fighting * 3 < u->men || fresh) && age >= d / slow - d / (u->speed > slow ? u->speed : slow) + (u->kind & ARCHER && !named(u, "Combo") ? 2 : 0))
                attack_move(u, (float)b[P_X], (float)b[P_Y]);
            break;
        case STEP_BACK: if (back.found) move(u, back.x, back.y); break;
        case HOLD_ON: case CLOSE_UP:
            if (d > CLOSED && !u->fighting) move(u, c.x, c.y);
            else if (n->v[N_GUARDS] != b[P_SINCE]) { n->v[N_GUARDS] = b[P_SINCE]; guard(u, u->x, u->y); }
            break;
        case MARCH:
            if (u->fighting && !hurry) break;
            if (d > TOGETHER + 150) n->v[N_PLACE] = STRAGGLER; else if (d < CLOSED && n->v[N_PLACE] == STRAGGLER) n->v[N_PLACE] = IN_LINE;
            if (waits && d < TOGETHER) { if (n->v[N_GUARDS] != *wait) { n->v[N_GUARDS] = *wait; guard(u, u->x, u->y); } }
            else if (house) attack(u, house);
            else if (distance(u, gx, gy) < 250) { if (n->v[N_GUARDS] != b[P_SINCE]) { n->v[N_GUARDS] = b[P_SINCE]; guard(u, u->x, u->y); } }   // there
            else if (n->v[N_PLACE] == STRAGGLER) { if (frame() - n->v[N_FOLLOWED] > 15) { n->v[N_FOLLOWED] = frame(); move(u, c.x, c.y); } }
            else if (u->speed > slow * 1.3f && head) {       // the fast ones walk behind the head of the foot soldiers
                if (distance(u, head) > 180 && frame() - n->v[N_FOLLOWED] > 20) { n->v[N_FOLLOWED] = frame(); move(u, head->x, head->y); }
            } else {
                float mine = distance(u, gx, gy);
                if (mine < rear - 220) n->v[N_PLACE] = AHEAD;
                if (mine > rear - 80) n->v[N_PLACE] = IN_LINE;
                if (n->v[N_PLACE] == AHEAD) { if (n->v[N_GUARDS] != frame() / 50) { n->v[N_GUARDS] = frame() / 50; guard(u, u->x, u->y); } } else move(u, gx, gy);
            }
        }
    }
}
// Is a friendly base within reach under attack? Once called, a body stays until the place is nearly clear, or it would run to and fro.
static int called_to(int body, float x, float y, float *gx, float *gy) {
    int *called = &player_note()->v[P_CALLED], bit = 1 << body, i, f;
    float bx, by;
    for (i = -1; i < 16; ++i) {                              // the own base first
        f = i < 0 ? me() : i;
        if (!base_of(f, &bx, &by) || is_enemy_player(f) || gap(x, y, bx, by) > REACH) continue;
        if (men_near(bx, by, 900, ENEMY, TROOPS | HERO) < (*called & bit ? 8 : 22)) continue;
        *gx = bx; *gy = by; *called |= bit;
        return 1;
    }
    *called &= ~bit;
    return 0;
}
// A fight at home is won when the enemies there are gone within 40 s of being many
static void watch_home(int *p, float hx, float hy) {
    int threat = men_near(hx, hy, 900, ENEMY, TROOPS | HERO);
    if (threat >= 25 && threat >= p[P_THREAT]) { p[P_THREAT] = threat; p[P_THREAT_AT] = frame(); }
    if (p[P_THREAT] == 0 || (threat * 4 >= p[P_THREAT] && frame() - p[P_THREAT_AT] <= 300)) return;
    if (threat * 4 < p[P_THREAT] && frame() - p[P_THREAT_AT] < 200) { p[P_COUNTER_UNTIL] = frame() + 450; say("home_fight_won", 0, p[P_THREAT], threat); }
    p[P_THREAT] = 0;
}
static void army() {
    int *p = player_note()->v, forming = 0, there = 0, goal, body;
    float hx, hy, gx, gy, mx, my, x, y, d;
    Unit *u;
    if (!base_of(me(), &hx, &hy)) return;
    Spot at[3] = {{0, 0, 0}, centre_of(FRONT), centre_of(SECOND)}, &front = at[FRONT];
    watch_home(p, hx, hy);
    if (counter("nx_PingGo") == 1 && marker("NXPingPlace", &gx, &gy)) goal = counter("nx_PingAttack") == 1 ? BEACON_ATTACK : BEACON;
    else if (called_to(0, hx, hy, &gx, &gy)) goal = DEFEND;
    else if (!enemy_base(&front, &gx, &gy)) return;                  // no enemy base is left: the scripts hunt down the rest
    else goal = frame() < p[P_COUNTER_UNTIL] ? COUNTER_ATTACK : PUSH;
    if (goal != p[P_GOAL]) {
        static const char *const NAMES[] = {"goal_push", "goal_defend", "goal_counter_attack", "goal_beacon", "goal_beacon_attack"};
        p[P_GOAL] = goal; say(NAMES[goal], 0, whole(gx), whole(gy));
    }
    int at_home = goal == DEFEND && gap(gx, gy, hx, hy) < 10, everybody = goal != PUSH && !at_home;   // at home the waiting troops are where they are needed
    if (front.found && front.found < ENOUGH / 2 && goal == PUSH && !foes_near(front.x, front.y, SIGHT).found)   // too few to go on: back to the next ones
        for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) if (body_of(u) == FRONT) { note(u)->v[N_BODY] = FORMING; front.found = 0; }
    d = gap(hx, hy, gx, gy); if (d < 1) d = 1;
    mx = hx + (gx - hx) / d * (d < GATHER ? d : GATHER); my = hy + (gy - hy) / d * (d < GATHER ? d : GATHER);
    for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) {
        Note *n = note(u);
        int member = soldier(u) && (sent(u) || (waiting(u) && (everybody || n->v[N_BODY])));
        if (member && distance(u, hx, hy) < 700 && ((n->v[N_BODY] && !everybody && waiting(u)) || !claim(u, 3))) member = 0;   // home again, or kept there by something more important
        if (!member) { if (n->v[N_BODY]) { n->v[N_BODY] = NOBODY; release(u); } continue; }
        if (n->v[N_BODY] == NOBODY) n->v[N_BODY] = front.found && distance(u, front.x, front.y) < 900 ? FRONT : FORMING;
        if (n->v[N_BODY] == SECOND && (front.found == 0 || gap(front.x, front.y, at[SECOND].x, at[SECOND].y) < 500)) n->v[N_BODY] = FRONT;
        if (n->v[N_BODY] != FORMING) continue;
        if (distance(u, mx, my) < 1500) forming += weight(u);
        if (distance(u, mx, my) < CLOSED) there += weight(u);
    }
    // They leave when most are there, nobody waits more than 25 s for the rest, and at home everybody fights at once
    int leave_now = at_home ? forming : there >= ENOUGH && (there * 10 >= forming * 8 || frame() - p[P_FORMING] > 125);
    if (leave_now) say("leaves", 0, there, forming);
    if (leave_now || there < ENOUGH) p[P_FORMING] = frame();
    for (u = 0; (u = next(u, OWN, TROOPS)) != 0;) {
        Note *n = note(u);
        if (n->v[N_BODY] != FORMING) continue;
        if (leave_now && distance(u, mx, my) < 1500) n->v[N_BODY] = front.found ? SECOND : FRONT;
        else if (claim(u, 3) && !u->fighting && distance(u, mx, my) > 250) move(u, mx, my);
    }
    for (body = FRONT; body <= SECOND; ++body) {
        float brave = goal == BEACON_ATTACK ? 0.25f : goal == PUSH ? 0.7f : 0.5f;
        x = gx; y = gy;
        if (goal < BEACON && at[body].found) {               // each goes to the base under attack near it, else to the enemy, the second by way of the first
            if (called_to(body, at[body].x, at[body].y, &x, &y)) brave = gap(x, y, hx, hy) < 10 ? 0.25f : 0.5f;
            else if (!enemy_base(&at[body], &x, &y)) continue;
            else if (body == SECOND && front.found) { x = front.x; y = front.y; }
        }
        lead(body, x, y, brave, body == FRONT ? at[SECOND].found + forming : 0, goal >= BEACON);
    }
}

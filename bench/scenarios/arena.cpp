// Headless runner only. Optional consecutive rounds share engine time and RNG, not troops or brain memory.
enum { SPAWN = 35, START = 45, FINISH = 245, CAPACITY = 8, PERIOD = 250 };
struct Entrant { int id, upgraded; };
struct Force { Entrant units[CAPACITY]; int count, player; const char *policy; };
static Force arena[2];
static int outsiders, rounds;
static void reset(int now);

static int number(const char *&p, char delimiter) {
    int n = 0;
    if (*p < '0' || *p > '9') fatal("arena: expected a number");
    while (*p >= '0' && *p <= '9') {
        n = 10 * n + *p++ - '0';
        if (n > 4000) fatal("arena: number out of range");
    }
    if (*p++ != delimiter) fatal("arena: missing delimiter");
    return n;
}
static Ptr arena_team(const char *player) {
    for (int i = 0; i < s_unit_count; ++i) {
        Unit *u = &s_units[i];
        Ptr team = PTR(u->object, 0x23C), proto = team ? PTR(team, 4) : 0;
        if (proto && same_text(text(PTR(player_at(u->player), 0x1C)), player) && contains(text(PTR(proto, 0x14)), "team")) return team;
    }
    fatal("arena: no default team"); return 0;
}
static void arena_spawn(int side, const char *spec, const char *policy) {
    if (!spec || !*spec || !policy || !*policy) fatal("arena: missing force or policy");
    Force &a = arena[side];
    Ptr team = arena_team(side ? "Player_2" : "Player_1");
    a.policy = policy;
    if (!same_text(policy, "0")) {
        int wanted = 1, found = 0;
        for (const char *c = policy; *c; ++c) if (*c == ',') ++wanted;
        for (int b = 0; b < BEHAVIOURS; ++b) found += listed(policy, LIST[b].name);
        if (found != wanted) fatal("arena: unknown or repeated policy");
    }
    while (*spec) {
        if (a.count == CAPACITY) fatal("arena: too many units");
        Entrant &e = a.units[a.count++];
        char name[64];
        int n = 0;
        while ((*spec >= 'A' && *spec <= 'Z') || (*spec >= 'a' && *spec <= 'z')) {
            if (n == 63) fatal("arena: unit name too long");
            name[n++] = *spec++;
        }
        name[n] = 0;
        if (!n || *spec++ != ',') fatal("arena: invalid unit name");
        float x = (float)number(spec, ','), y = (float)number(spec, ',');
        e.upgraded = number(spec, ';');
        // Shift whole lines sideways between screening rounds without consuming a game random number.
        y += (float)((frame() / PERIOD * (side ? 43 : 71) + 50) % 101 - 50);
        Name key(name);
        Ptr t = ENGINE(Ptr, (void *, void *, void *), 0x00137E80)(G(0x012EF1D8), 0, &key);
        if (!t) fatal(name);
        int none[4] = {0, 0, 0, 0};
        Ptr o = ENGINE(Ptr, (void *, void *, Ptr, Ptr, void *, int), 0x00138520)(G(0x012EF1D8), 0, t, team, none, 0);
        if (!o) fatal("arena: newObject failed");
        float at[3] = {x, y, 0};
        ENGINE(void, (void *, void *, float), 0x00132E40)(o, 0, side ? 0.0f : 3.14159f);
        ENGINE(void, (void *, void *, float *), 0x00132CE0)(o, 0, at);
        ENGINE(void, (void *), 0x001BDEA0)(o);
        e.id = I(o, 0x74); a.player = index_of(owner(o));
    }
    float x, y;
    if (!base_of(a.player, &x, &y)) fatal("arena: no keep");
    c_fprintf(s_log, "{\"ev\":\"force\",\"f\":%d,\"side\":%d,\"player\":%d,\"base\":[%.0f,%.0f],\"policy\":\"%s\"}\n", frame(), side, a.player, (double)x, (double)y, a.policy);
}
static int entrant(int id) {
    for (int side = 0; side < 2; ++side) for (int i = 0; i < arena[side].count; ++i)
        if (arena[side].units[i].id == id) return 1;
    return 0;
}
static void clear_field() {
    for (int i = 0; i < s_unit_count; ++i) {
        Unit *u = &s_units[i];
        if (!u->men || entrant(u->id)) continue;
        if (!(u->kind & (ARMY | WORKER)) && !((u->kind & BUILDING) && contains(text(PTR(player_at(u->player), 0x1C)), "Creeps"))) continue;
        // Unselectable construction workers respawn at their own keep, even with the economy switched off.
        if (!named(u, "WorkerNoSelect")) for (int j = 0; j < s_unit_count; ++j)
            if (entrant(s_units[j].id) && s_units[j].men && distance(u, &s_units[j]) < 800) {
                if (++outsiders <= 6) c_fprintf(s_log, "{\"ev\":\"outsider\",\"f\":%d,\"name\":\"%s\",\"id\":%d,\"at\":[%.0f,%.0f]}\n", frame(), u->name, u->id, (double)u->x, (double)u->y);
                break;
            }
        // GameLogic::destroyObject on soldiers first: never leave a horde with dangling members.
        for (int m = u->first_man; m >= 0; m = s_next_man[m]) if (s_men[m] != u->object)
            ENGINE(void, (void *, void *, Ptr), 0x0038B0C0)(TheGameLogic, 0, s_men[m]);
        ENGINE(void, (void *, void *, Ptr), 0x0038B0C0)(TheGameLogic, 0, u->object);
        s_built = -1;
    }
}
static int equip(Unit *u, int apply) {
    static const char *const upgrades[] = {"Upgrade_RohanFireArrows", "Upgrade_RohanHeavyArmor"};
    int count = 0;
    for (int i = 0; i < 2; ++i) {
        Name key(upgrades[i]);
        Ptr t = ENGINE(Ptr, (void *, void *, void *), 0x0010B0E0)(G(0x012EF188), 0, &key);
        if (!t) fatal(upgrades[i]);
        if (apply) { // As in Team::giveUpgrade: give it to this horde, not to its entire team.
            Ptr h = horde_of(u->object);
            if (!h) fatal("arena: not a horde");
            VIRTUAL(void, (void *, void *, Ptr), h, 0xAC)(h, 0, t);
        }
        for (int m = u->first_man; m >= 0; m = s_next_man[m])
            count += ENGINE(unsigned char, (void *, void *, Ptr), 0x001C9F50)(s_men[m], 0, t);
    }
    return count;
}
static int arena_frame() {
    if (frame() == 25) {
        const char *n = c_getenv("BFME_ARENA_ROUNDS");
        if (!n) fatal("arena: missing round count");
        rounds = number(n, 0);
        if (!rounds || rounds > 12) fatal("arena: expected 1..12 rounds");
    }
    if (frame() < 25 || frame() >= rounds * PERIOD) return 0;
    int t = frame() % PERIOD;
    if (t == FINISH + 1 && frame() / PERIOD + 1 < rounds) {
        arena[0].count = arena[1].count = outsiders = 0;
        reset(0); // The brain's own new-match reset. Allow eight seconds for bodies and projectiles to clear.
    }
    // Without this the economy scripts recruit our fighters and even merge Uruks with crossbows before START.
    for (int p = 0; p < I(ThePlayerList, 0x10); ++p) {
        s_player = player_at(p);
        if (hard_ai(s_player)) set_flag("AI_On", 0);
    }
    take_stock();
    forget_the_dead();
    clear_field();
    if (t == SPAWN) {
        arena_spawn(0, c_getenv("BFME_ARENA_A"), c_getenv("BFME_POLICY_A"));
        arena_spawn(1, c_getenv("BFME_ARENA_B"), c_getenv("BFME_POLICY_B"));
    }
    if (t < START - 5 || t > FINISH) return 0;
    if (frame() % 5 == 0) {
        int alive = 0;
        c_fflush(0);
        for (int side = 0; side < 2; ++side) for (int i = 0; i < arena[side].count; ++i) {
            Entrant &e = arena[side].units[i];
            Unit *u = lookup(e.id);
            if (!u || !u->men) continue;
            int upgrades = e.upgraded ? equip(u, t == START - 5) : 0;
            if (t < START) continue;
            ++alive;
            c_fprintf(s_log, "{\"ev\":\"fighter\",\"f\":%d,\"side\":%d,\"slot\":%d,\"upgrades\":%d,\"name\":\"%s\",\"id\":%d,\"player\":%d,\"men\":%d,\"hp\":%.3f,\"at\":[%.3f,%.3f],\"formation\":%d,\"target\":%d,\"fighting\":%d,\"order\":%d}\n",
                frame(), side, i, upgrades, u->name, e.id, u->player, u->men, (double)u->hp, (double)u->x, (double)u->y, u->formation, u->target, u->fighting, u->order);
        }
        if (t >= START) c_fprintf(s_log, "{\"ev\":\"arena\",\"f\":%d,\"outsiders\":%d,\"alive\":%d,\"orders\":[%d,%d]}\n", frame(), outsiders, alive, s_orders[arena[0].player], s_orders[arena[1].player]);
        c_fflush(s_log);
    }
    return t >= START && t < FINISH;
}
static void arena_policy() {
    const char *names = arena[0].player == me() ? arena[0].policy : arena[1].policy;
    for (int b = 0; b < BEHAVIOURS; ++b) s_enabled[b] = listed(names, LIST[b].name);
}
static void arena_advance() {
    // Attack-move to a known waypoint, then only to enemies in sight. Same claim and order budget as the tested policy.
    if ((frame() % PERIOD - START) % 40 >= 5) return;
    for (Unit *u = 0; (u = next(u, OWN, ARMY)) != 0;) {
        if (u->claimed || u->fighting) continue;
        Unit *e = nearest(u->x, u->y, 1200, ENEMY, ARMY);
        if (e) attack_move(u, e->x, e->y);
        else if (frame() % PERIOD < START + 5) attack_move(u, me() == arena[0].player ? 1760.0f : 2240.0f, 1700);
    }
}

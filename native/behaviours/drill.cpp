// Gives one order of each sort to the player's units in turn and logs whether it was done. For testing brain.cpp in a
// game after a change; it ruins the player's game.
static void next_test(PlayerNote *p) {                       // every other test is an ability, which is seldom possible
    enum { ABILITY = 10 };
    if (p->v[0] != ABILITY) p->v[0] = ABILITY; else { p->v[7] = (p->v[7] + 1) % ABILITY; p->v[0] = p->v[7]; }
}
static void drill() {
    enum { FORMATION, FORMATION_BACK, GUARD, FACE, STOP, ATTACK_MOVE, ATTACK, COMBINE, ENTER, LEAVE, ABILITY, TESTS, SECONDS = 12 };
    static const char *NAMES[] = {"did_formation", "did_formation_back", "did_guard", "did_face", "did_stop", "did_attack_move", "did_attack", "did_combine", "did_enter",
                                  "did_leave", "did_ability"};
    enum { SELF, AT_ENEMY, AT_SPOT, BUTTONS = 14 };
    static const struct { const char *name; int how; } BUTTON[BUTTONS] = {
        {"Command_SpecialAbilityHornOfGondor", SELF}, {"Command_SpecialAbilityLurtzCarnage", SELF}, {"Command_SpecialAbilityWargHowl", SELF}, {"Command_SpecialAbilityRoar", SELF},
        {"Command_SpecialAbilityWizardBlastNew", AT_ENEMY}, {"Command_SpecialAbilityWoundArrow", AT_ENEMY}, {"Command_SpecialAbilityIsengardWizardBlast", AT_ENEMY},
        {"Command_LurtzCripple", AT_ENEMY}, {"Command_RohanEomerSpear", AT_ENEMY}, {"Command_SarumanFireball", AT_ENEMY}, {"Command_GimliAxeThrow", AT_ENEMY},
        {"Command_RohanGimliLeap", AT_SPOT}, {"Command_SpecialAbilityArrowStorm", AT_SPOT}, {"Command_SpecialAbilityCaptainOfGondor", AT_SPOT}};
    if (frame() < 500) return;
    PlayerNote *p = player_note();                           // 0 test, 1 unit, 2 frame it began, 3 what was there before
    set_counter("nx_Drill", counter("nx_Drill") + 1); set_flag("nx_DrillFlag", !flag("nx_DrillFlag"));
    Unit *u = unit(p->v[1]);
    if (p->v[1] && frame() - p->v[2] < SECONDS * 5 && u) {
        claim(u, 3);
        if (p->v[0] == ABILITY && (ability(u, BUTTON[p->v[3]].name) == RECHARGING || u->order == USING_ABILITY)) p->v[6] = 1;
        return;
    }
    if (p->v[1]) {
        int test = p->v[0], done = 0;
        if (u) switch (test) {
        case FORMATION: case FORMATION_BACK: done = u->formation == (test == FORMATION ? 1 : 0); break;
        case GUARD: done = u->order == GUARDING || u->fighting; break;
        case FACE: case STOP: done = u->order == IDLE; break;
        case ATTACK_MOVE: done = distance(u, (float)p->v[4], (float)p->v[5]) < p->v[3] || u->fighting; break;
        case ATTACK: done = u->target == p->v[3] || !unit(p->v[3]); break;
        case COMBINE: done = named(u, "Combo") || u->order == OTHER_ORDER; break;
        case ENTER: done = u->inside == p->v[3]; break;
        case LEAVE: done = u->inside == 0; break;
        case ABILITY: done = p->v[6]; break;
        } else done = test == COMBINE;                       // it has become part of the other one
        say(test == ABILITY ? BUTTON[p->v[3]].name : NAMES[test], u, done, u ? u->order : -1);
        if (u) release(u);
        p->v[1] = 0; next_test(p);
    }
    for (u = 0; (u = next(u, OWN, ARMY)) != 0 && p->v[1] == 0;) {
        int test = p->v[0], ok = 0, x = whole(u->x), y = whole(u->y);
        if (u->fighting && test != ATTACK && test != ABILITY) continue;
        if ((test == LEAVE) != (u->inside != 0) || !claim(u, 3)) continue;
        switch (test) {
        case FORMATION: ok = u->formation == 0 && set_formation(u, 1); break;
        case FORMATION_BACK: ok = u->formation == 1 && set_formation(u, 0); break;
        case GUARD: ok = guard(u, u->x, u->y); break;
        case FACE: ok = face(u, u->x + 100, u->y); break;
        case STOP: ok = stop(u); break;
        case ATTACK_MOVE: { float bx, by; if (base_of(me(), &bx, &by) && distance(u, bx, by) > 300) { x = whole(bx); y = whole(by); p->v[3] = whole(distance(u, bx, by)); ok = attack_move(u, bx, by); } break; }
        case ATTACK: { Unit *e = nearest(u->x, u->y, 600, ENEMY, ARMY); if (e) { p->v[3] = e->id; ok = attack(u, e); } break; }
        case COMBINE: for (Unit *o = 0; !ok && (o = next(o, OWN, BATTALION)) != 0;) if (o != u && distance(o, u) < 800) ok = combine(u, o); break;
        case ENTER: for (Unit *b = 0; !ok && (b = next(b, OWN | NEUTRAL, BUILDING | SIEGE)) != 0;) { p->v[3] = b->id; ok = enter(u, b); if (ok) say(b->name, u, b->id, b->side); } break;
        case LEAVE: ok = leave(u); break;
        case ABILITY: for (int i = 0; !ok && i < BUTTONS; ++i) if (ability(u, BUTTON[i].name) == READY) {
                Unit *e = nearest(u->x, u->y, 400, ENEMY, ARMY);
                p->v[3] = i;
                if (e) ok = BUTTON[i].how == SELF ? use(u, BUTTON[i].name) : BUTTON[i].how == AT_ENEMY ? use_on(u, BUTTON[i].name, e) : use_at(u, BUTTON[i].name, e->x, e->y);
            } break;
        }
        if (!ok) { release(u); continue; }
        p->v[1] = u->id; p->v[2] = frame(); p->v[4] = x; p->v[5] = y; p->v[6] = 0;
    }
    if (p->v[1] == 0) next_test(p);                          // nobody can do this one now
}

// Gandalf rides Shadowfax: up to the thickest crowd or a Nazgul, one power, and 450 away before the answer lands.
static void gandalf() {
    enum { READY_TO_RIDE, RIDING_IN, OUT };
    enum { AT_UNIT, AT_SPOT };
    static const char MOUNT[] = "Command_HeroGandalfToggleMounted";
    // The second button of each pair is in his command set after Gandalf the White. Range: a little less than the ini's. Few: soldiers in the crowd that make it worth it.
    // Cast: frames until it is done; a move before that calls it off.
    static const struct { const char *button; int how; float range, radius; int few, cast; } POWERS[] = {
        {"Command_SpecialAbilityWizardBlast", AT_UNIT, 70, 100, 8, 14}, {"Command_SpecialAbilityWizardBlastNew", AT_UNIT, 70, 100, 8, 14},
        {"Command_GondorGandalfLightningSword", AT_SPOT, 255, 110, 10, 23}, {"Command_GondorGandalfLightningSwordNew", AT_SPOT, 255, 110, 10, 23},
        {"Command_GondorGandalfIstariLight", AT_UNIT, 165, 0, 0, 14}, {"Command_GondorGandalfIstariLightNew", AT_UNIT, 165, 0, 0, 14}};
    enum { POWER_COUNT = sizeof(POWERS) / sizeof(POWERS[0]), LIGHT = 4, SEARCH = 700 };
    for (Unit *g = 0; (g = next(g, OWN, HERO)) != 0;) {
        if (!named(g, "GondorGandalf") || g->inside) continue;
        Note *n = note(g);                                   // v[0] state, v[1] target, v[2] power, v[3] frame the state began
        int age = frame() - n->v[3], i;
        Unit *e, *foe = nearest(g->x, g->y, 500, ENEMY, ARMY);
        if (n->v[0] == OUT) {
            i = n->v[2];
            if (age < POWERS[i].cast) { claim(g, 3); continue; }
            if (age < POWERS[i].cast + 5) say(ability(g, POWERS[i].button) == RECHARGING ? "cast" : "cast_failed", g, i, men_near(g->x, g->y, 120, ENEMY, TROOPS));
            float bx, by;
            if (age > 70 || foe == 0 || distance(g, foe) > 400 || !base_of(me(), &bx, &by)) { say("out", g, age, foe ? whole(distance(g, foe)) : -1); n->v[0] = READY_TO_RIDE; n->v[3] = frame(); release(g); continue; }
            float d = distance(g, bx, by);
            if (claim(g, 3) && d > 50) { d = d > 450 ? 450 / d : 1; move(g, g->x + (bx - g->x) * d, g->y + (by - g->y) * d); }
            continue;
        }
        if (n->v[0] == RIDING_IN) {
            e = unit(n->v[1]); i = n->v[2];
            int state = ability(g, POWERS[i].button);
            if (state != READY || e == 0 || age > 60 || g->health < 0.35f) {
                say(state == READY ? "gave_up" : "casts", g, i, state == READY ? age : men_near(g->x, g->y, 120, ENEMY, TROOPS));
                n->v[0] = OUT; n->v[3] = state == READY ? frame() - POWERS[i].cast - 5 : frame();
                continue;
            }
            if (!claim(g, 3)) continue;
            if (distance(g, e) > POWERS[i].range) move(g, e->x, e->y);
            else if (POWERS[i].how == AT_SPOT) use_at(g, POWERS[i].button, e->x, e->y);
            else use_on(g, POWERS[i].button, e);
            continue;
        }
        if (g->speed < 70 && (foe == 0 || distance(g, foe) > 250) && ability(g, MOUNT) == READY && age > 25) {
            if (claim(g, 6) && use(g, MOUNT)) { say("mounts", g, whole(g->speed), 0); n->v[3] = frame(); }
            continue;
        }
        if (g->health < 0.6f || g->speed < 70 || age < 15) continue;
        Unit *best = 0;
        int power = 0, most = 0;
        for (i = 0; i < POWER_COUNT; ++i) {
            if (ability(g, POWERS[i].button) != READY) continue;
            for (e = 0; (e = next(e, ENEMY, ARMY)) != 0;) {
                if (distance(g, e) > SEARCH || men_near(e->x, e->y, 300, ENEMY, HERO) > 2 || (POWERS[i].range < 200 && men_near(e->x, e->y, 250, ENEMY, TROOPS) > 45)) continue;   // into a whole army nobody rides twice
                int worth;
                if (i >= LIGHT) worth = e->kind & HERO ? 14 + (e->kind & FLYER ? 10 : 0) : e->kind & TROLL ? 12 : 0;
                else { worth = men_near(e->x, e->y, POWERS[i].radius, ENEMY, INFANTRY | CAVALRY); if (worth < POWERS[i].few || (e->kind & PIKE && e->formation == 1)) worth = 0; }
                if (worth > most) { most = worth; best = e; power = i; }
            }
        }
        if (best == 0 || !claim(g, 3)) continue;
        n->v[0] = RIDING_IN; n->v[1] = best->id; n->v[2] = power; n->v[3] = frame();
        say(POWERS[power].button, g, best->id, most);
        move(g, best->x, best->y);
    }
}

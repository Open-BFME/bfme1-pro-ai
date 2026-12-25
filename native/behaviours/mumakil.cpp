// Mumakil walk through the enemy, they do not attack him. Two or more go side by side towards the biggest crowd in sight,
// the ones in front waiting for the last, walk through it at the same moment, turn round behind it and do it again. One
// alone waits beside the army for the second, unless the crowd in front of it is a present.
enum { GATHERING, MARCHING, CHARGING };                          // player note 0; 1 since when; 2, 3 the crowd; 4, 5 the way there in thousandths; 6 how long a charge may take; 7 how far behind them it ends
static float crowd_value(float x, float y, int herd, int *men) {   // what stands within one passage's width, in soldiers
    float value = 0;
    *men = 0;
    for (Unit *e = 0; (e = next(e, ENEMY, ARMY)) != 0;) {
        if (e->kind & FLYER || e->inside || distance(e, x, y) > 140) continue;
        float each = 10.0f / e->full;                            // half a battalion counts the same whether it began with five or ten
        if (e->kind & BATTALION) value += e->men * each * (e->kind & CAVALRY ? 1.5f : e->kind & ARCHER ? 1.2f : e->kind & PIKE ? 0.3f : 1);
        else value += e->kind & (HERO | SIEGE) ? 8 : 0;
        if (e->kind & ARCHER && herd < 3 && (has_upgrade(e, "Upgrade_GondorFireArrows") || has_upgrade(e, "Upgrade_RohanFireArrows") || has_upgrade(e, "Upgrade_IsengardFireArrows")))
            value -= 3 * e->men * each;                          // fire makes them run wild
        *men += e->men;
    }
    return value;
}
static Unit *biggest_crowd(float x, float y, float radius, int herd, float *value, int *men) {
    Unit *best = 0;
    *value = 0;
    for (Unit *e = 0; (e = next(e, ENEMY, TROOPS | SIEGE)) != 0;) {
        float d = distance(e, x, y);
        int n;
        if (d > radius || e->kind & FLYER || e->inside) continue;
        float v = crowd_value(e->x, e->y, herd, &n) * (1 - d / (2 * radius));
        if (v > *value) { *value = v; *men = n; best = e; }
    }
    return best;
}
static void mumakil() {
    enum { HERD = 6, ABREAST = 90, SIGHT = 900, TOGETHER = 700, RUN = 220, BEYOND = 200, LEVEL = 70 };
    PlayerNote *p = player_note();
    Unit *herd[HERD], *m = 0;
    int count = 0, i, j, gone_by = 0, men = 0;
    float x = 0, y = 0, value;
    while ((m = next(m, OWN, MONSTER)) != 0) {
        if (!named(m, "Mumakil") || m->inside) continue;
        Note *n = note(m);                                   // 0: since when it is on its way home to heal, -1 when that is of no use; 1: waits for the others
        if (n->v[0] > 0 ? m->health < 0.7f && frame() - n->v[0] < 750 : n->v[0] == 0 && m->health < 0.3f) {     // it heals by itself after half a minute without a fight
            float hx, hy;
            if (!base_of(me(), &hx, &hy)) continue;
            if (n->v[0] == 0) { say("goes_home", m, whole(m->health * 100), 0); n->v[0] = frame(); }
            if (claim(m, 3) && distance(m, hx, hy) > 220) move(m, hx, hy);
            continue;
        }
        if (n->v[0] > 0) { say("is_back", m, whole(m->health * 100), 0); n->v[0] = m->health < 0.7f ? -1 : 0; release(m); }   // one that burns does not heal
        if (count && distance(m, herd[0]) > TOGETHER) { if (claim(m, 3)) move(m, herd[0]->x, herd[0]->y); continue; }
        if (count < HERD) { herd[count++] = m; x += m->x; y += m->y; }
    }
    if (count == 0) { p->v[0] = GATHERING; return; }
    x /= count; y /= count;
    if (p->v[0] != CHARGING) {
        Unit *e = p->v[0] == GATHERING ? biggest_crowd(x, y, SIGHT, count, &value, &men) : biggest_crowd((float)p->v[2], (float)p->v[3], 250, count, &value, &men);   // it walks as well
        // the crowd must be worth the passage; for one alone it must be three battalions' worth and near
        if (e == 0 || value < 6 || (count == 1 && (value < 24 || distance(e, x, y) > 400))) {
            p->v[0] = GATHERING;
            for (i = 0; i < count; ++i) {
                Unit *friends = nearest(herd[i]->x, herd[i]->y, 1500, OWN, INFANTRY), *foe = nearest(herd[i]->x, herd[i]->y, 250, ENEMY, ARMY);
                if (count > 1 || foe || friends == 0) { release(herd[i]); continue; }        // two follow the scripts until there is somebody to run over
                if (claim(herd[i], 3)) { if (note(herd[i])->v[2] == 0) { note(herd[i])->v[2] = 1; say("waits_for_another", herd[i], 0, 0); } if (distance(herd[i], friends) > 200) move(herd[i], friends->x, friends->y); }
            }
            return;
        }
        if (p->v[0] == GATHERING) { p->v[0] = MARCHING; p->v[1] = frame(); say("crowd", e, whole(value * 10), men); }
        float d = distance(e, x, y);
        p->v[2] = whole(e->x); p->v[3] = whole(e->y); p->v[4] = whole(d > 1 ? (e->x - x) / d * 1000 : 1000); p->v[5] = whole(d > 1 ? (e->y - y) / d * 1000 : 0);
    }
    float dx = p->v[4] / 1000.0f, dy = p->v[5] / 1000.0f, cx = (float)p->v[2], cy = (float)p->v[3], hindmost = 1e9f, foremost = -1e9f, aside[HERD], along[HERD];
    for (i = 0; i < count; ++i) {                                // how far each has come on the line to the crowd, and how far off it
        along[i] = (herd[i]->x - cx) * dx + (herd[i]->y - cy) * dy;
        aside[i] = (herd[i]->y - cy) * dx - (herd[i]->x - cx) * dy;
        if (along[i] < hindmost) hindmost = along[i];
        if (along[i] > foremost) foremost = along[i];
    }
    if (p->v[0] == MARCHING && ((foremost > -RUN - 60 && foremost - hindmost < LEVEL) || foremost > -130)) {
        p->v[0] = CHARGING; p->v[1] = frame(); p->v[7] = BEYOND;
        for (i = 0; i < count; ++i) while (p->v[7] > 0 && !reachable(herd[i], cx + dx * p->v[7], cy + dy * p->v[7])) p->v[7] -= 40;    // a river or a wall behind them
        p->v[6] = whole((p->v[7] - hindmost) / 45 * 5 * 1.3f);
        for (i = 0; i < count; ++i) say("charges", herd[i], count, whole(foremost - hindmost));
    }
    for (i = 0; i < count; ++i) {                                // lanes from side to side in the order in which they stand
        Note *n = note(herd[i]);
        int place = 0;
        for (j = 0; j < count; ++j) if (aside[j] < aside[i] || (aside[j] == aside[i] && j < i)) ++place;
        float lane = (place - (count - 1) * 0.5f) * ABREAST, at = p->v[0] == CHARGING ? (float)p->v[7] : (float)-RUN;
        if (!claim(herd[i], 3)) continue;
        if (along[i] > p->v[7] - 60) ++gone_by;
        n->v[1] = p->v[0] == MARCHING && along[i] - hindmost > (n->v[1] ? 20 : LEVEL);
        if (n->v[1]) stop(herd[i]); else move(herd[i], cx + dx * at - dy * lane, cy + dy * at + dx * lane);
    }
    int age = frame() - p->v[1];
    if (p->v[0] == CHARGING && (gone_by == count || age > p->v[6])) {
        for (i = 0; i < count; ++i) say("is_through", herd[i], age, whole(herd[i]->health * 100));
        p->v[0] = GATHERING;                                     // and round again, together
    }
}

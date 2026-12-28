// Mumakil walk through the enemy, they do not attack him. They wait at home until there are two, leave with the next push and
// walk beside its foot soldiers. When a crowd is in sight they go for the biggest one side by side, the ones in front waiting
// for the last, walk through it at the same moment, turn round behind it and do it again. One alone goes home and waits for
// the second, unless the crowd in front of it is a present.
enum { GATHERING, MARCHING, CHARGING };                          // player note 0; 1 since when; 2, 3 the crowd; 4, 5 the way there in thousandths; 6 how long a charge may take; 7 how far behind them it ends; 8 they have left home; 9, 10 where they follow the army to
static float crowd_value(float x, float y, int herd, int *men) {   // what stands within one passage's width, in soldiers
    float value = 0;
    *men = 0;
    for (Unit *e = 0; (e = next(e, ENEMY, ARMY)) != 0;) {
        float each = 10.0f / e->full;                            // half a battalion counts the same whether it began with five or ten
        if (e->kind & PIKE && distance(e, x, y) < 260) value -= 0.6f * e->men * each;     // spears hurt them most, also from beside their way
        if (e->kind & (FLYER | PIKE) || e->inside || distance(e, x, y) > 140) continue;
        if (e->kind & BATTALION) value += e->men * each * (e->kind & CAVALRY ? 1.5f : e->kind & ARCHER ? 1.2f : 1);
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
        if (d > radius || e->kind & FLYER || e->inside || (e->kind & CAVALRY && e->order == MOVING && d > 350)) continue;    // riders on the move are not to be caught
        float v = crowd_value(e->x, e->y, herd, &n) * (1 - d / (2 * radius));
        if (v > *value) { *value = v; *men = n; best = e; }
    }
    return best;
}
// The middle of the foot soldiers the scripts have sent out
static Spot push_at() {
    Spot best = {0, 0, 0};
    if (ruled()) { best.found = army_out(&best.x, &best.y); return best; }
    for (Unit *u = 0; (u = next(u, OWN, INFANTRY)) != 0;) {
        if (!(u->kind & BATTALION) || !sent(u)) continue;
        Spot s = {0, 0, 0};
        for (Unit *o = 0; (o = next(o, OWN, INFANTRY)) != 0;) if (o->kind & BATTALION && sent(o) && distance(o, u) < 450) { s.x += o->x * o->men; s.y += o->y * o->men; s.found += o->men; }
        if (s.found > best.found) best = s;
    }
    if (best.found) { best.x /= best.found; best.y /= best.found; }
    return best;
}
static void mumakil() {
    enum { HERD = 6, ABREAST = 90, SIGHT = 900, FAR_SIGHT = 1400, TOGETHER = 700, RUN = 220, BEYOND = 200, LEVEL = 70, PUSH_OF = 20, REST_OF = 10, OUT_OF_HOME = 1100 };
    PlayerNote *p = player_note();
    Unit *herd[HERD], *m = 0, *first = 0, *fit[HERD];
    int count = 0, i, j, gone_by = 0, men = 0, healthy = 0, home = 0;
    float x = 0, y = 0, value, hx, hy, wx, wy;
    if (!base_of(me(), &hx, &hy)) return;
    while ((m = next(m, OWN, MONSTER)) != 0) {
        if (!named(m, "Mumakil") || m->inside) continue;
        Note *n = note(m);                                   // 0: since when it is on its way home to heal, -1 when that is of no use; 1: waits for the others
        if (n->v[0] > 0 ? m->health < 0.7f && frame() - n->v[0] < 750 : n->v[0] == 0 && m->health < 0.3f) {     // it heals by itself after half a minute without a fight
            if (n->v[0] == 0) { say("goes_home", m, whole(m->health * 100), 0); n->v[0] = frame(); }
            if (claim(m, 3) && distance(m, hx, hy) > 220) move(m, hx, hy);
            continue;
        }
        if (n->v[0] > 0) { say("is_back", m, whole(m->health * 100), 0); n->v[0] = m->health < 0.7f ? -1 : 0; }   // one that burns does not heal
        if (healthy == HERD) continue;
        fit[healthy++] = m;
        home += distance(m, hx, hy) < OUT_OF_HOME;
        if (first == 0 || (distance(m, hx, hy) > distance(first, hx, hy)) == (p->v[8] != 0)) first = m;      // the one farthest out leads, at home the one that has come least far
    }
    if (healthy == 0) { p->v[0] = GATHERING; p->v[8] = 0; return; }
    Spot push = push_at();
    if (!enemy_base(&wx, &wy)) { wx = hx; wy = hy + 1; }      // only outposts are left
    float way = gap(hx, hy, wx, wy);                         // their place at home is in front of the keep, where the army gathers too
    wx = hx + (wx - hx) / way * 350; wy = hy + (wy - hy) / way * 350;
    for (i = 0; i < healthy; ++i) {
        m = fit[i];
        if (distance(m, first) <= TOGETHER) { herd[count++] = m; x += m->x; y += m->y; continue; }
        if (!claim(m, 3)) continue;
        if (distance(m, hx, hy) < OUT_OF_HOME && home < 2) { if (distance(m, wx, wy) > 150) move(m, wx, wy); }    // the next pair
        else move(m, first->x, first->y);
    }
    x /= count; y /= count;
    int together = p->v[8] || count == healthy;              // at home nobody leaves before all stand together
    for (i = 0; i < count; ++i) if (!p->v[8] && distance(herd[i], wx, wy) > 250) together = 0;
    if (p->v[0] != CHARGING) {
        Unit *e = p->v[0] == GATHERING ? biggest_crowd(x, y, (float)(count > 1 && together ? FAR_SIGHT : SIGHT), count, &value, &men) : biggest_crowd((float)p->v[2], (float)p->v[3], 250, count, &value, &men);   // it walks as well
        // the crowd must be worth the passage; for one alone it must be three battalions' worth and near
        if (e == 0 || value < (distance(e, x, y) > 600 ? 14 : 8) || (count == 1 && (value < 24 || distance(e, x, y) > 400))) {
            p->v[0] = GATHERING;
            int go = count > 1 && (p->v[8] ? push.found >= REST_OF : push.found >= PUSH_OF && together);     // they go on until the push has melted away
            if (go != (p->v[8] != 0)) { p->v[8] = go; say(go ? "herd_leaves" : "herd_goes_home", first, count, push.found); }
            if (go) {                                        // a little behind the foot soldiers, who walk as fast as they do
                float dx = hx - push.x, dy = hy - push.y, l = root(dx * dx + dy * dy) + 1;
                float tx = push.x + dx / l * 120, ty = push.y + dy / l * 120;
                if (gap(tx, ty, (float)p->v[9], (float)p->v[10]) > 130) { p->v[9] = whole(tx); p->v[10] = whole(ty); }
                wx = (float)p->v[9]; wy = (float)p->v[10];
            }
            for (i = 0; i < count; ++i) if (claim(herd[i], 3) && distance(herd[i], wx + 80.0f * (i & 1), wy + 80.0f * (i >> 1)) > 100) move(herd[i], wx + 80.0f * (i & 1), wy + 80.0f * (i >> 1));
            return;
        }
        float d = distance(e, x, y);
        int fresh = p->v[0] == GATHERING;
        if (fresh) { p->v[0] = MARCHING; p->v[1] = frame(); say("crowd", e, whole(value * 10), men); }
        if (fresh || distance(e, (float)p->v[2], (float)p->v[3]) > (d > 500 ? 150 : 60)) {     // no new order for every step of theirs
            p->v[2] = whole(e->x); p->v[3] = whole(e->y); p->v[4] = whole(d > 1 ? (e->x - x) / d * 1000 : 1000); p->v[5] = whole(d > 1 ? (e->y - y) / d * 1000 : 0);
        }
    }
    float dx = p->v[4] / 1000.0f, dy = p->v[5] / 1000.0f, cx = (float)p->v[2], cy = (float)p->v[3], hindmost = 1e9f, foremost = -1e9f, aside[HERD], along[HERD];
    for (i = 0; i < count; ++i) {                                // how far each has come on the line to the crowd, and how far off it
        along[i] = (herd[i]->x - cx) * dx + (herd[i]->y - cy) * dy;
        aside[i] = (herd[i]->y - cy) * dx - (herd[i]->x - cx) * dy;
        if (along[i] < hindmost) hindmost = along[i];
        if (along[i] > foremost) foremost = along[i];
    }
    int shot_at = 0;                                         // standing still for the others under fire costs more than arriving alone
    for (i = 0; i < count; ++i) if (nearest(herd[i]->x, herd[i]->y, 300, ENEMY, ARCHER)) shot_at = 1;
    if (p->v[0] == MARCHING && ((foremost > -RUN - 60 && foremost - hindmost < LEVEL) || foremost > -130 || (shot_at && foremost > -400))) {
        p->v[0] = CHARGING; p->v[1] = frame(); p->v[7] = BEYOND;
        for (i = 0; i < count; ++i) while (p->v[7] > 0 && !reachable(herd[i], cx + dx * p->v[7], cy + dy * p->v[7])) p->v[7] -= 40;    // a river or a wall behind them
        p->v[6] = whole((p->v[7] - hindmost) / 45 * 5 * 1.3f);
        say("charge_at", herd[0], p->v[2], p->v[3]);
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

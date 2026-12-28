// Mordor's trolls. At home they stand bunched at their cage and defend it together. In the field they are one fist: they walk
// with the foot soldiers and no faster than their drummer, wait for him and for each other in front of the enemy, all hit the
// same battalion, step back to the drummer when they are being hurt, and come again. A troll that is badly hurt walks home, and
// comes back once it has healed, or when it turns out that it does not heal (only trolls with a level do). The scripts gather
// them and send them when four or five are ready; two or three who have waited long go along with the next foot soldiers.
static int army_falls_back(float x, float y);                // goals.cpp
enum { T_STEP_UNTIL, T_HIT_FROM, T_WAITS, T_TARGET, T_SAID, T_GX, T_GY, T_BX, T_BY, T_READY, T_OUT_UNTIL, T_LED };      // PlayerNote
enum { N_HEALTH, N_CHECKED, N_HURT, N_RESTS };               // Note; N_HURT: 1 on its way home or healing, -1 it does not heal
static void fist_goes(Unit **fist, int count, float x, float y) {              // together to one place, with a new order only when that has moved
    int *p = player_note()->v;
    if (gap(x, y, (float)p[T_GX], (float)p[T_GY]) > 100) { p[T_GX] = whole(x); p[T_GY] = whole(y); }
    for (int i = 0; i < count; ++i) if (distance(fist[i], (float)p[T_GX], (float)p[T_GY]) > 90) move(fist[i], (float)p[T_GX], (float)p[T_GY]);
}
static void fist_says(const char *what, int code, const Unit *u, int a, int b) { int *p = player_note()->v; if (p[T_SAID] != code) { p[T_SAID] = code; say(what, u, a, b); } }
static void fist_backs(Unit **fist, int count, int seconds, float x, float y) {
    int *p = player_note()->v;
    p[T_STEP_UNTIL] = frame() + seconds * 5; p[T_HIT_FROM] = p[T_STEP_UNTIL]; p[T_BX] = whole(x); p[T_BY] = whole(y); p[T_SAID] = 0;
    fist_goes(fist, count, x, y);
}
static void lead_fist(Unit **fist, int count, int hit, float hx, float hy) {
    enum { CLOSE = 190, SIGHT_OF = 500, WAIT_MOST = 12 * 5 };
    int *p = player_note()->v, i, all = 1;
    float x = 0, y = 0, gx, gy;
    Unit *u, *drum = 0, *e;
    for (i = 0; i < count; ++i) { x += fist[i]->x / count; y += fist[i]->y / count; }
    for (i = 0; i < count; ++i) if (distance(fist[i], x, y) > 160) all = 0;
    for (u = 0; (u = next(u, OWN, TROLL)) != 0;) if (named(u, "Drummer") && distance(u, x, y) < 1000 && (drum == 0 || distance(u, x, y) < distance(drum, x, y))) drum = u;
    Spot foot = {0, 0, 0};                                   // the foot soldiers they go with
    for (u = 0; (u = next(u, OWN, INFANTRY)) != 0;) if (u->kind & BATTALION && distance(u, x, y) < 900 && distance(u, hx, hy) > 700) { foot.x += u->x * u->men; foot.y += u->y * u->men; foot.found += u->men; }
    if (foot.found) { foot.x /= foot.found; foot.y /= foot.found; }
    e = nearest(x, y, SIGHT_OF, ENEMY, TROOPS | HERO | SIEGE);
    if (frame() < p[T_STEP_UNTIL]) { fist_goes(fist, count, (float)p[T_BX], (float)p[T_BY]); return; }
    if (e == 0) {
        p[T_WAITS] = 0; p[T_TARGET] = 0;
        if (ruled()) { for (i = 0; i < count; ++i) release(fist[i]); return; }
        if (foot.found >= 25) { gx = foot.x; gy = foot.y; }
        else if (count < 3 || men_near(hx, hy, 900, ENEMY, TROOPS | HERO) >= 22) { gx = hx; gy = hy; }
        else if (!enemy_base(&gx, &gy)) { for (i = 0; i < count; ++i) release(fist[i]); return; }
        // whoever is behind is waited for: the drummer walks 44 and they 75
        if (!all) { fist_says("gathers", 1, fist[0], count, 0); fist_goes(fist, count, x, y); }
        else if (drum && distance(drum, x, y) > (p[T_SAID] == 2 ? 110 : 280) && distance(drum, gx, gy) > gap(x, y, gx, gy)) { fist_says("waits_for_drummer", 2, fist[0], count, whole(distance(drum, x, y))); for (i = 0; i < count; ++i) guard(fist[i], fist[i]->x, fist[i]->y); }
        else if ((u = house_near(x, y, 700, 0)) != 0 && (foot.found < 25 || gap(x, y, gx, gy) < 350)) { fist_says("razes", 7, fist[0], count, u->id); for (i = 0; i < count; ++i) if (!fist[i]->fighting) attack(fist[i], u); }
        else { fist_says("walks", 3, fist[0], count, foot.found); fist_goes(fist, count, gx, gy); }
        return;
    }
    float d = distance(e, x, y);
    int behind = foot.found >= 25 && gap(foot.x, foot.y, e->x, e->y) > d + 250, late = drum && distance(drum, x, y) > CLOSE;
    int touched = 0;
    for (i = 0; i < count; ++i) touched += fist[i]->fighting && nearest(fist[i]->x, fist[i]->y, 90, ENEMY, TROOPS | HERO) != 0;
    if (touched) p[T_WAITS] = 0; else if (p[T_WAITS] == 0) p[T_WAITS] = frame();
    float strength = odds(x, y, e->x, e->y);
    if (strength < (touched ? 0.3f : 0.6f) && gap(x, y, hx, hy) > 700) {
        say("too_strong", fist[0], count, whole(strength * 100));
        if (foot.found >= 25 && gap(foot.x, foot.y, e->x, e->y) > d + 150) fist_backs(fist, count, 5, foot.x, foot.y); else fist_backs(fist, count, 5, hx, hy);
        return;
    }
    if (!touched && d > 170 && frame() - p[T_WAITS] < WAIT_MOST && (behind || late || !all)) {      // not one after the other into the enemy
        fist_says("waits_before_enemy", 4, fist[0], count, behind * 100 + late * 10 + !all);
        if (behind && gap(foot.x, foot.y, x, y) > 300) fist_goes(fist, count, foot.x, foot.y);
        else if (late) fist_goes(fist, count, drum->x, drum->y);      // to meet him: he is slow, and in reach of him they hit half as hard again and take half
        else fist_goes(fist, count, x, y);
        return;
    }
    if (hit && touched && frame() - p[T_HIT_FROM] >= 20) {
        say("step_back", fist[0], count, hit);
        float bx = x - e->x, by = y - e->y;                  // towards the drummer, else straight away from them
        if (drum && distance(drum, x, y) > 60 && distance(drum, e) > d) { bx = drum->x - x; by = drum->y - y; }
        float l = root(bx * bx + by * by) + 1;
        fist_backs(fist, count, 3, x + bx / l * 200, y + by / l * 200);
        return;
    }
    Unit *target = unit(p[T_TARGET]);
    if (target == 0 || distance(target, x, y) > 350) { target = e; p[T_TARGET] = e->id; }
    fist_says("hits", 6, fist[0], count, drum ? whole(distance(drum, x, y)) : -1);
    for (i = 0; i < count; ++i) if (!fist[i]->fighting || distance(fist[i], x, y) > 250) attack(fist[i], target);
}
static void trolls() {
    enum { MOST = 16 };
    float hx, hy, cx, cy;
    Unit *t, *fist[MOST], *centre = 0;
    int hit = 0, count = 0, most = 1, ready = 0, drummer = 0, *p = player_note()->v;
    Spot push = push_at();
    if (!nearest(0, 0, 100000, OWN, TROLL) || !base_of(me(), &hx, &hy)) return;
    Unit *cage = 0;
    for (Unit *b = 0; (b = next(b, OWN, BUILDING)) != 0;) if (named(b, "TrollCage")) { cage = b; break; }
    if (cage) { float d = distance(cage, hx, hy); if (d < 1) d = 1; cx = cage->x + (hx - cage->x) / d * 130; cy = cage->y + (hy - cage->y) / d * 130; }   // on its inner side, out of the walls
    else { cx = hx; cy = hy; }
    Unit *raider = nearest(cx, cy, 900, ENEMY, TROOPS | HERO | SIEGE);
    for (t = 0; (t = next(t, OWN, TROLL)) != 0;) {
        if (named(t, "Drummer")) { drummer |= distance(t, cx, cy) < 700; continue; }
        Note *n = note(t);
        int now = whole(t->health * 1000), away = distance(t, cx, cy) > 1000;
        if (frame() - n->v[N_CHECKED] >= 15) { if (n->v[N_CHECKED] && n->v[N_HEALTH] - now > 120 && away) ++hit; n->v[N_HEALTH] = now; n->v[N_CHECKED] = frame(); }
        if (n->v[N_HURT] == 0 && now < 400) { n->v[N_HURT] = 1; n->v[N_RESTS] = 0; }
        else if (n->v[N_HURT] == 1) {
            if (now > 800) n->v[N_HURT] = 0;
            else if (!away && distance(t, cx, cy) < 300) {   // healing begins after half a minute without a fight
                if (n->v[N_RESTS] == 0) n->v[N_RESTS] = frame();
                if (frame() - n->v[N_RESTS] > 300 && now < 400) { n->v[N_HURT] = -1; say("does_not_heal", t, now, 0); }
            }
        }
        if (ruled() && n->v[N_HURT] != 1 && !away) { release(t); continue; }      // at home the general has them in his army
        if (n->v[N_HURT] == 1 || !away) {
            if (n->v[N_HURT] != 1 && begins(t->team, "AI Attack")) { release(t); continue; }   // on its way out with the others
            if (!claim(t, 3)) continue;
            ready += n->v[N_HURT] != 1;
            if (raider && !away) { if (!t->fighting) attack_move(t, raider->x, raider->y); }
            else if (n->v[N_HURT] != 1 && frame() < p[T_OUT_UNTIL] && push.found) { if (distance(t, push.x, push.y) > 150 && (t->order != MOVING || frame() % 25 < 5)) move(t, push.x, push.y); }
            else if (n->v[N_HURT] == 1 ? distance(t, cx, cy) > 200 : distance(t, cx, cy) > 200 && !t->fighting) move(t, cx, cy);
            continue;
        }
        if (!ruled() && men_near(t->x, t->y, 400, OWN, TROLL) < 2 && men_near(t->x, t->y, 400, FRIEND, INFANTRY) < 12) {   // the last one leaves
            if (claim(t, 5)) move(t, cx, cy);
            continue;
        }
        int around = 0;
        for (Unit *o = 0; (o = next(o, OWN, TROLL)) != 0;) if (!named(o, "Drummer") && note(o)->v[N_HURT] != 1 && distance(o, t) < 450) ++around;
        if (around > most) { most = around; centre = t; }
    }
    if (ready < 2) p[T_READY] = 0; else if (p[T_READY] == 0) p[T_READY] = frame();
    if (ready >= 2 && frame() - p[T_READY] > (ready > 2 ? 45 : 90) * 5 && !raider && drummer && push.found >= 25 && gap(push.x, push.y, cx, cy) < 1400 && frame() >= p[T_OUT_UNTIL]) {
        p[T_OUT_UNTIL] = frame() + 300; p[T_READY] = 0; say("go_along", 0, ready, push.found);
    }
    if (centre == 0 || counter("nx_PingGo") == 1) return;    // one or none stays with the army, and a beacon calls everybody
    if (ruled()) {                                           // his army walks with them and falls back with them; here they are led while an enemy is near
        Unit *e = nearest(centre->x, centre->y, p[T_LED] ? 620.0f : 500.0f, ENEMY, TROOPS | HERO | SIEGE);
        p[T_LED] = frame() < p[T_STEP_UNTIL] || (e && reachable(centre, e->x, e->y));
        if (!p[T_LED] || army_falls_back(centre->x, centre->y)) { for (t = 0; (t = next(t, OWN, TROLL)) != 0;) if (!named(t, "Drummer") && note(t)->v[N_HURT] != 1) release(t); return; }
    }
    for (t = 0; (t = next(t, OWN, TROLL)) != 0;)
        if (count < MOST && !named(t, "Drummer") && note(t)->v[N_HURT] != 1 && distance(t, cx, cy) > 1000 && distance(t, centre) < 700 && claim(t, 2)) fist[count++] = t;
    if (count >= 2) lead_fist(fist, count, hit, hx, hy);
}

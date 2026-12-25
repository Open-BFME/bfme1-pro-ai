// Mordor's trolls. At home they stand bunched at their cage and defend it together. In the field they go in as a fist, hit,
// step back when they are being hurt, and come again; a troll that is badly hurt walks home. The scripts gather them and
// send them when four or five are ready; the way there is the army's business.
static void trolls() {
    enum { T_STEP_UNTIL, T_HIT_FROM };                       // PlayerNote
    enum { N_HEALTH, N_CHECKED, N_HURT };                    // Note
    float hx, hy, cx, cy;
    int *p = player_note()->v, fist = 0, hit = 0, pressed = 0;
    Unit *t, *first = 0;
    if (!nearest(0, 0, 100000, OWN, TROLL) || !base_of(me(), &hx, &hy)) return;
    Unit *cage = 0;
    for (Unit *b = 0; (b = next(b, OWN, BUILDING)) != 0;) if (named(b, "TrollCage")) { cage = b; break; }
    if (cage) { float d = distance(cage, hx, hy); if (d < 1) d = 1; cx = cage->x + (hx - cage->x) / d * 130; cy = cage->y + (hy - cage->y) / d * 130; }   // on its inner side, out of the walls
    else { cx = hx; cy = hy; }
    Unit *raider = nearest(cx, cy, 900, ENEMY, TROOPS | HERO | SIEGE);
    for (t = 0; (t = next(t, OWN, TROLL)) != 0;) {
        if (named(t, "Drummer")) continue;
        Note *n = note(t);
        int now = whole(t->health * 1000);
        if (frame() - n->v[N_CHECKED] >= 15) { if (n->v[N_CHECKED] && n->v[N_HEALTH] - now > 120) ++hit; n->v[N_HEALTH] = now; n->v[N_CHECKED] = frame(); }
        if (now < 400) n->v[N_HURT] = 1; else if (now > 800) n->v[N_HURT] = 0;
        int away = distance(t, cx, cy) > 1000;
        if (n->v[N_HURT] || !away) {
            if (n->v[N_HURT] == 0 && begins(t->team, "AI Attack")) { release(t); continue; }   // on its way out with the others
            if (!claim(t, 3)) continue;
            if (raider && !away) { if (!t->fighting) attack_move(t, raider->x, raider->y); }
            else if (n->v[N_HURT] ? distance(t, cx, cy) > 200 : distance(t, cx, cy) > 200 && !t->fighting) move(t, cx, cy);
            continue;
        }
        Unit *foe = nearest(t->x, t->y, 300, ENEMY, TROOPS | HERO);
        if (foe && men_near(t->x, t->y, 400, FRIEND, INFANTRY | TROLL) < 12 && men_near(t->x, t->y, 400, OWN, TROLL) < 2) {   // the last one leaves
            if (claim(t, 5)) move(t, cx, cy);
            continue;
        }
        if (foe) { ++fist; if (first == 0) first = t; }
    }
    if (first == 0 || men_near(first->x, first->y, 300, FRIEND, INFANTRY) < 20) return;   // alone they stay with the army
    Spot foe = foes_near(first->x, first->y, 350);
    pressed = hit && foe.found;
    if (pressed && frame() >= p[T_STEP_UNTIL] && frame() - p[T_HIT_FROM] >= 20) { p[T_STEP_UNTIL] = frame() + 15; p[T_HIT_FROM] = p[T_STEP_UNTIL]; say("step_back", first, fist, hit); }
    for (t = 0; (t = next(t, OWN, TROLL)) != 0;) {
        if (named(t, "Drummer") || note(t)->v[N_HURT] || distance(t, first) > 450 || distance(t, cx, cy) <= 1000 || !claim(t, 2)) continue;
        if (frame() < p[T_STEP_UNTIL]) move(t, hx, hy);
        else if (!t->fighting) attack_move(t, foe.x, foe.y);
    }
}

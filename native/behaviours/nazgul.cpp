// A Nazgul flies alone: dives on siege engines and archers where few others can shoot at him, is away again after ten
// seconds or when it hurts, and flies home to heal (35 points a second once nobody has hit him for 13 seconds).
// Note: 0 state, 1 frame it began, 2 target and 3 health in percent when the dive began, or 2 and 3 where he flies
static int army_out(float *x, float *y);                      // goals.cpp: where the general's army is on its push
static int towers_near(float x, float y) {
    int n = 0;
    for (Unit *b = 0; (b = next(b, ENEMY, BUILDING)) != 0;) if ((named(b, "BattleTower") || named(b, "SentryTower")) && distance(b, x, y) < 320) ++n;
    return n;
}
// What the archers and heroes who can shoot at him over this target take from him in one dive, as a part of what he has
static float dive_cost(const Unit *n, const Unit *t) {
    float lost = 0;
    for (Unit *e = 0; (e = next(e, ENEMY, ARCHER | HERO)) != 0;)
        if (e != t && e->range > 100 && distance(e, t) < 280) lost += damage(e, n) * e->men * 4;
    return lost / n->hp;
}
static int nazgul_unwelcome(const Unit *n, const Unit *t) {
    return dive_cost(n, t) > 0.3f || towers_near(t->x, t->y) > 1 || men_near(t->x, t->y, 150, ENEMY, PIKE) > 8;
}
static Unit *nazgul_target(const Unit *n) {
    Unit *best = 0;
    float most = 0;
    for (Unit *e = 0; (e = next(e, ENEMY, SIEGE | ARCHER | WORKER)) != 0;) {
        float d = distance(n, e);
        if (d > 1200 || e->inside || e->kind & HERO || nazgul_unwelcome(n, e)) continue;
        float value = e->kind & SIEGE ? 60.0f : e->kind & WORKER ? 8.0f : (float)e->men * (e->kind & CAVALRY ? 3 : 2);
        if (men_near(e->x, e->y, 250, FRIEND, TROOPS) > 5) value *= 1.5f;   // helps our own men there
        value /= 400 + d;
        if (value > most) { most = value; best = e; }
    }
    return best;
}
static void nazgul() {
    enum { FREE, COMING, STRIKING, LEAVING, HEALING };
    static const char *NAMES[] = {"free", "dive", "strike", "leave", "heal"};
    float x, y;
    for (Unit *u = 0; (u = next(u, OWN, HERO)) != 0;) {
        if (!named(u, "MordorFellBeast") || !base_of(me(), &x, &y)) continue;
        Note *n = note(u);
        int state = n->v[0], age = frame() - n->v[1], again = 0;
        Unit *t = unit(n->v[2]);
        if (state != HEALING && u->health < 0.45f) state = HEALING;
        else if (state == HEALING && u->health > 0.9f) state = FREE;
        else if (state == LEAVING && age > 25) state = FREE;
        else if (state == COMING || state == STRIKING) {
            if (t == 0) state = age > 25 && state == STRIKING ? LEAVING : FREE;
            else if (dive_cost(u, t) > 0.5f || u->health * 100 < n->v[3] - 25 || age > (state == COMING ? 100 : 50)) state = LEAVING;
            else if (state == COMING && distance(u, t) < 120) state = STRIKING;
        }
        if (state == FREE) {
            t = nazgul_target(u);
            if (t) { state = COMING; again = 1; n->v[2] = t->id; n->v[3] = whole(u->health * 100); }
        }
        if (state != n->v[0] || again) {
            say(NAMES[state], u, state == COMING ? n->v[2] : age, whole(u->health * 100));
            if (t) say(t->name, t, t->men, whole(t->hp));
            n->v[0] = state; n->v[1] = frame();
            if (state == LEAVING) {                          // 500 towards home
                float d = distance(u, x, y), part = d > 500 ? 500 / d : 1;
                n->v[2] = whole(u->x + (x - u->x) * part); n->v[3] = whole(u->y + (y - u->y) * part);
            }
        }
        if (state == FREE && ruled()) {                      // nobody else has orders for him: over the army, or home
            float ax = x, ay = y;
            army_out(&ax, &ay);
            if (claim(u, 3) && distance(u, ax, ay) > 250) move(u, ax, ay);
            continue;
        }
        if (state == FREE) { release(u); continue; }
        if (!claim(u, 3)) continue;
        if (state == HEALING) move(u, x, y);
        else if (state == LEAVING) move(u, (float)n->v[2], (float)n->v[3]);
        else {
            attack(u, t);
            if (men_near(u->x, u->y, 120, ENEMY, ARMY) > 25) use(u, "Command_SpecialAbilityScreech");   // he takes less for some seconds
        }
    }
}

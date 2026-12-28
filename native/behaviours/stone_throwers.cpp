// Treebeard and the Ents throw stones as far as a catapult throws, take thirty times what a catapult takes, and need no workshop: they are what
// opens a castle for a side without engines. They go behind the general's army, throw at towers, halls and the gate of a shut castle, and use their
// fists on whoever comes close. Without a push Treebeard is a hero like another (`leaders`). Note: 0 frame of the last change of weapon, 1 going home to heal
static int throws_stones(const char *name) { return contains(name, "TreeBerd") || contains(name, "RohanEnt"); }
static int throws_stones(const Unit *u) { return throws_stones(u->name); }
static int stone_worth(const Unit *b, int shut) {
    return b->kind & SIEGE ? 110 : gate_door(b) ? (shut ? 120 : 0) : !stands(b) ? 0 : b->range > 0 || named(b, "Tower") ? 100 : makes_troops(b) ? 90 : named(b, "Keep") ? 70 : 50;
}
static void stone_throwers() {
    enum { REACH_OF_STONES = 560, CLOSE = 110, SEEK = 1100, WITH_ARMY = 800, BEHIND = 200, CHANGE = 25 };
    static const float WORN = 0.35f, RESTED = 0.75f;
    float ax = 0, ay = 0, hx, hy, bx, by;
    if (!ruled() || !base_of(me(), &hx, &hy)) return;
    int out = push_place(&bx, &by) ? army_out(&ax, &ay) : 0, shut = out && shut_at(bx, by);     // with the pushes the engines go with: he walks as slowly
    for (Unit *u = 0; (u = next(u, OWN, HERO | MONSTER)) != 0;) {
        if (!throws_stones(u) || u->inside) continue;
        Note *n = note(u);
        int called = u->kind & SUMMONED;
        n->v[1] = !called && u->health < (n->v[1] ? RESTED : WORN);
        if (n->v[1]) { if (claim(u, 3) && distance(u, hx, hy) > 200) move(u, hx, hy); continue; }
        if (!called && !out) { release(u); continue; }
        Unit *close = nearest(u->x, u->y, CLOSE, ENEMY, TROOPS | HERO), *best = 0;
        float most = 0, from_army = out ? distance(u, ax, ay) : 0;
        for (Unit *b = 0; (b = next(b, ENEMY, BUILDING | SIEGE)) != 0;) {
            float d = distance(u, b), walk_ = d > REACH_OF_STONES ? d - REACH_OF_STONES : 0;
            int worth_ = stone_worth(b, shut);
            if (d > SEEK || worth_ <= 0 || (walk_ > 0 && from_army > WITH_ARMY)) continue;
            float score = worth_ - walk_ * 0.1f + (b->id == u->target ? 25 : 0);
            if (score > most) { most = score; best = b; }
        }
        if (!claim(u, 3)) continue;
        const char *button = named(u, "TreeBerd") ? "Command_ToggleTreebeardRockThrow" : "Command_ToggleEntRockThrow";
        int stones_ = other_weapon(u);                       // his range is the same either way, for he would throw a rock he happens to hold
        if ((close ? stones_ : best && !stones_) && frame() - n->v[0] > CHANGE && use(u, button)) { n->v[0] = frame(); say(close ? "fists" : "stones", u, close ? close->id : best->id, whole(u->range)); continue; }
        if (close && !stones_) attack(u, close);
        else if (best) { if (u->target != best->id) say(best->name, u, best->id, whole(best->hp)); attack(u, best); }
        else if (out && from_army > BEHIND) move(u, ax, ay);
    }
}

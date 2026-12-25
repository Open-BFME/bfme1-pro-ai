// Theoden's Glorious Charge: for 15 seconds the riders around him lose no speed over the people they ride down and spears
// hardly hurt them. It reaches whoever is near when he raises his sword, so the riders stop beside him for it; then `cavalry`
// sees that every ride has become cheap and rides.
static void glorious_charge() {
    static const char *const CHARGE = "Command_SpecialAbilityTheodenGloriousCharge";
    enum { REACH = 230, CROWD = 20 };
    PlayerNote *p = player_note();                           // 0: the frame he raised his sword
    Unit *king = 0, *u = 0;
    while ((u = next(u, OWN, HERO)) != 0) if (named(u, "RohanTheoden")) king = u;
    if (king == 0 || king->inside) { p->v[0] = 0; return; }
    if (p->v[0] == 0) {
        if (king->speed < 70 || ability(king, CHARGE) != READY) return;          // on foot, too young, or not rested
        int riders = 0, most = 0;
        for (u = 0; (u = next(u, OWN, CAVALRY)) != 0;) if (u->kind & BATTALION && !(u->kind & ARCHER) && distance(u, king) < REACH) ++riders;
        for (u = 0; (u = next(u, ENEMY, INFANTRY)) != 0;) if (distance(u, king) > 110 && distance(u, king) < 400) {
            int men = men_near(u->x, u->y, 130, ENEMY, INFANTRY);
            if (men > most) most = men;
        }
        if (riders < 2 || most < CROWD || nearest(king->x, king->y, 90, ENEMY, ARMY) || !claim(king, 3)) return;
        p->v[0] = frame();
        say("glorious_charge", king, riders, most);
    }
    int age = frame() - p->v[0];
    if (age < 15) {                                          // he needs one second to raise it and one to lower it
        claim(king, 3);
        use(king, CHARGE);
    } else { release(king); p->v[0] = 0; }
    for (u = 0; (u = next(u, OWN, CAVALRY)) != 0;) {
        if (!(u->kind & BATTALION) || distance(u, king) > REACH + 40) continue;
        if (age < 8) { if (claim(u, 2)) stop(u); } else release(u);
    }
}

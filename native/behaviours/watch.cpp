// Gives no orders: writes every unit the player sees to the log, every 20 seconds. For looking at a game.
static void watch() {
    if (frame() % 100 / 5) return;
    for (Unit *u = 0; (u = next(u, ANYONE, ARMY | WORKER | BUILDING | FLAG)) != 0;) describe(u);
}

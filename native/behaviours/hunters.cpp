// Heroes' damage abilities. First choice: several of them within a few seconds on one enemy hero, together with every
// soldier near him, and only when all that can kill him; a hero who survives walks home and heals. Players chase for about
// ten seconds, then turn back. Otherwise each ability goes where it does most: siege engines, riders, the thick of a crowd.
enum Shape { ONE, CONE /* in front of the caster */, RING /* around the target */, SPOT /* the same, but the button asks for a place */, AROUND /* around the caster */, MELEE /* he fights better for a while */ };
struct Spell {
    const char *hero, *button, *weapon;
    int shape;
    float range, radius;
    int hunts;                                               // hits one hero hard
    int least;                                               // gold worth of damage that is worth a cast: more for a long recharge
    const char *rule;                                        // the scripts' flag that keeps their own rule for it quiet: it takes the nearest enemy
};
static const Spell SPELLS[] = {
    {"Lurtz", "Command_LurtzCripple", "IsenguardLurtzBowStun", ONE, 325, 0, 1, 150, "NX calm b_Lurtz - Use Cripple on Enemy Sighted"},
    {"Lurtz", "Command_SpecialAbilityLurtzCarnage", 0, MELEE, 0, 80, 0, 150, "NX calm b_Lurtz - Use Carnage on High Threat"},
    {"Saruman", "Command_SarumanFireball", "SarumanFireball", RING, 250, 30, 0, 150, "NX calm b_Saruman - Use Fireball on High Threat"},
    {"Saruman", "Command_SpecialAbilityIsengardWizardBlast", "SarumanWizardBlast", CONE, 80, 110, 0, 150, "NX calm b_Saruman - Use Wizard Blast on High Threat"},
    {"Saruman", "Command_SpecialAbilityDominateEnemy", 0, SPOT, 180, 60, 0, 250, "NX calm b_Saruman - Use Dominate on High Threat"},
    {"Gandalf", "Command_GondorGandalfIstariLight", "GandalfStaffWeapon", ONE, 180, 0, 1, 250, "NX calm b_Gandalf - Use Istari Light on Sighted Enemy"},
    {"Gandalf", "Command_SpecialAbilityWizardBlast", "GandalfWizardBlast", CONE, 80, 110, 0, 120, "NX calm b_Gandalf - Use Wizard Blast on High Threat"},
    {"Gandalf", "Command_GondorGandalfLightningSword", "GandalfLightningSwordBlastWeapon", SPOT, 275, 100, 0, 300, "NX calm b_Gandalf - Use Lightning Sword on Sighted Enemy"},
    {"Gandalf", "Command_SpecialAbilityWordOfPower", "GandalfWordOfPower", AROUND, 0, 200, 0, 700, "NX calm b_Gandalf - Use Word of Power on High Threat"},
    // the same buttons once he is Gandalf the White; the scripts do not know them
    {"Gandalf", "Command_GondorGandalfIstariLightNew", "GandalfStaffWeapon", ONE, 180, 0, 1, 250, 0},
    {"Gandalf", "Command_SpecialAbilityWizardBlastNew", "GandalfWizardBlast", CONE, 80, 110, 0, 120, 0},
    {"Gandalf", "Command_GondorGandalfLightningSwordNew", "GandalfLightningSwordBlastWeapon", SPOT, 275, 100, 0, 300, 0},
    {"Gandalf", "Command_SpecialAbilityWordOfPowerNew", "GandalfWordOfPower", AROUND, 0, 200, 0, 700, 0},
    {"Faramir", "Command_SpecialAbilityWoundArrow", "FaramirWoundArrow", ONE, 325, 0, 1, 150, "NX calm b_Faramir - Use Wound Arrow on Enemy Sighted"},
    {"Eomer", "Command_RohanEomerSpear", "RohanEomerSpear", ONE, 275, 0, 1, 90, "NX calm b_Eomer - Use Spear on Attacking"},
    {"Eowyn", "Command_EowynSmite", "RohanEowynSmiteThrown", ONE, 275, 0, 1, 150, "NX calm b_Eowyn - Use Smite on Enemy Sighted"},
    {"Legolas", "Command_LegolasHawkStrike", "LegolasHawkStrike", RING, 400, 20, 1, 120, "NX calm b_Legolas - Use Hawk Strike on Sighted Enemy"},
    {"Legolas", "Command_SpecialAbilityArrowStorm", "LegolasBowArrowStorm", SPOT, 320, 100, 0, 250, "NX calm b_Legolas - Use Arrow Storm on High Threat"},
    {"Gimli", "Command_GimliAxeThrow", "RohanGimliAxeThrown", RING, 200, 15, 1, 90, "NX calm b_Gimli - Use Axe Throw on Low Threat"},
    {"Gimli", "Command_RohanGimliLeap", "RohanGimliLeap", SPOT, 140, 70, 0, 150, "NX calm b_Gimli - Use Leap on Low Threat"},
    {"Gimli", "Command_SpecialAbilitySlayer", 0, MELEE, 0, 80, 0, 150, "NX calm b_Gimli - Use Slayer on High Threat"},
    {"Aragorn", "Command_SpecialAbilityBladeMaster", 0, MELEE, 0, 80, 0, 200, "NX calm b_Aragorn - Use Blade Master on Sighted Enemy"},
    {"Gothmog", "Command_SpecialAbilityGothmogStrike", "GothmogStrikeWeapon", ONE, 20, 0, 1, 150, 0},
};
enum { SPELL_COUNT = sizeof(SPELLS) / sizeof(SPELLS[0]) };

static int prey(const Unit *e) { return !e->inside && !named(e, "EyeOfSauron") && !named(e, "Gollum"); }
static float strength(float x, float y, float radius, int sides) {
    float hp = 0;
    for (Unit *u = 0; (u = next(u, sides, ARMY)) != 0;) if (distance(u, x, y) <= radius && !named(u, "EyeOfSauron")) hp += u->hp;
    return hp;
}
static float hit(const Unit *u, const Spell *s, const Unit *e) { return damage(u, e, s->weapon) * (named(u, "Legolas") && s->hunts ? 2 : 1); }   // two hawks
// What the spell is worth on one soldier of this enemy, in gold
static float hunt_worth(const Unit *u, const Spell *s, const Unit *e) {
    float gold = named(e, "_Slaved") ? 60.0f : e->kind & SIEGE ? 600.0f : e->kind & MONSTER ? 600.0f : e->kind & CAVALRY ? 90.0f : e->kind & (ARCHER | PIKE) ? 30.0f : 20.0f;
    float share = s->weapon ? hit(u, s, e) * e->men / e->hp : 0.5f;
    if (e->kind & HERO) return share >= 1 ? 1500.0f : share * 150;       // wounds heal: a hero is for the hunt, or for the last blow
    return gold * (share > 1 ? 1.0f : share);
}

// ---- One cast. Note of a hero: 0 spell + 1, 1 frame it began, 2 target, 3 ordered; without a cast: 1 frame since when he has been in a fight with one ready, 3 not before
// While he casts, the scripts' rules for his other abilities have to wait as well: two at once break each other off
static const struct { const char *hero, *rule; } OTHERS[] = {
    {"Saruman", "NX calm b_Saruman - Use Speech Craft on High Threat"},
    {"Legolas", "NX calm b_Legolas - Use Knife Fighter on High Threat"}, {"Legolas", "NX calm b_Legolas - Use Train Archers on Ready"},
    {"Aragorn", "NX calm b_Aragorn - Use Elendil on High Threat"}, {"Aragorn", "NX calm b_Aragorn - Use Oath Breakers on High Threat"},
    {"Eowyn", "NX calm b_Eowyn - Use Shield Maiden on Attacking"}, {"Eowyn", "NX calm b_Eowyn - Use Disguise on No Threat"},
    {"Faramir", "NX calm b_Faramir - Use Rousing Speech on Attacking"}};
static void quiet_others() {                                // bits of the rules held back now: note 7 of the player
    PlayerNote *p = player_note();
    int casting = 0, i;
    for (Unit *u = 0; (u = next(u, OWN, HERO)) != 0;)
        for (i = 0; i < sizeof(OTHERS) / sizeof(OTHERS[0]); ++i) if (note(u)->v[0] && named(u, OTHERS[i].hero)) casting |= 1 << i;
    for (i = 0; i < sizeof(OTHERS) / sizeof(OTHERS[0]); ++i) if ((casting ^ p->v[7]) >> i & 1) set_flag(OTHERS[i].rule, casting >> i & 1);
    p->v[7] = casting;
}
static int castable(const Unit *u, const Spell *s) {         // Lurtz and Faramir shoot theirs with the bow, and the scripts give them the sword in a melee
    return named(u, s->hero) && !(s->range > 300 && u->range < 100) && ability(u, s->button) == READY;
}
static int begin(Unit *u, int spell, const Unit *target, const char *why, float value) {
    if (!claim(u, 3)) return 0;
    Note *n = note(u);
    n->v[0] = spell + 1; n->v[1] = frame(); n->v[2] = target->id; n->v[3] = 0;
    say(why, u, target->id, whole(value)); say(SPELLS[spell].button, u, target->id, whole(distance(u, target)));
    return 1;
}
static void go_on(Unit *u) {
    Note *n = note(u);
    const Spell *s = &SPELLS[n->v[0] - 1];
    Unit *t = unit(n->v[2]);
    int now = ability(u, s->button), done = now == RECHARGING;
    if (now == LOCKED && n->v[3] && claim(u, 3) && frame() - n->v[1] < 60) return;   // under way: an order from the scripts would break it off
    if (done || t == 0 || frame() - n->v[1] > 35 || !claim(u, 3)) {
        say(done ? "cast" : "no_cast", u, n->v[2], frame() - n->v[1]);
        release(u);
        n->v[0] = 0; n->v[1] = 0; n->v[3] = frame() + (done ? 0 : 25);
        return;
    }
    if (n->v[3]) return;                                     // a second order would start it over
    if (s->shape == MELEE || s->shape == AROUND ? use(u, s->button) : s->shape == SPOT ? use_at(u, s->button, t->x, t->y) : use_on(u, s->button, t)) n->v[3] = 1;
}

// ---- The hunt. Note of the player: 0 prey, 1 frame it began, 2 frame last seen, 3 and 4 where, 6 not before
enum { CHASE = 10, FAR_CHASE = 300 };
static int can_help(const Unit *u, const Unit *e) {          // reaches him in about three seconds
    if (u->inside || u->kind & SIEGE || (u->kind & HERO && u->range < 100)) return 0;
    float d = distance(u, e), reach = u->range > 100 ? u->range + 50 : u->kind & CAVALRY ? 250.0f : 130.0f;
    return d <= reach && (u->range > 100 || !(e->kind & FLYER));
}
static float blows(const Unit *u, const Unit *e, int held) {  // what this battalion does to him in a few seconds; no more than six find room around one man
    if (u->range > 100) return damage(u, e) * u->men * 4;
    return damage(u, e) * (u->men < 6 ? u->men : 6) * (held ? 3 : 1);
}
static int slow(const Unit *e) { return e->fighting || e->speed < 50; }   // our swords reach him
static float volley(const Unit *e, int *helpers) {           // what our abilities and soldiers near can do to him in that time
    float total = 0;
    int held = slow(e);
    for (Unit *u = 0; (u = next(u, OWN, HERO)) != 0;)
        for (int i = 0; i < SPELL_COUNT; ++i)
            if (SPELLS[i].hunts && u->health > 0.3f && note(u)->v[0] == 0 && distance(u, e) <= SPELLS[i].range + 80 && castable(u, &SPELLS[i])) {
                total += hit(u, &SPELLS[i], e);
                if (named(u, "Lurtz") && !(e->kind & FLYER)) held = 1;   // his arrow nails a hero to the ground for 30 seconds
            }
    for (Unit *a = 0; (a = next(a, OWN, ARMY)) != 0;) if (can_help(a, e)) { total += blows(a, e, held); ++*helpers; }
    return total;
}
static Unit *find_prey(float *chance) {
    Unit *best = 0;
    *chance = 1.2f;
    for (Unit *h = 0; (h = next(h, ENEMY, HERO)) != 0;) {
        int helpers = 0;
        if (!prey(h) || nearest(h->x, h->y, 420, OWN, ARMY) == 0) continue;
        if (strength(h->x, h->y, 300, ENEMY) > 1.5f * strength(h->x, h->y, 350, FRIEND)) continue;
        float c = volley(h, &helpers) / h->hp;
        if (helpers && c > *chance) { *chance = c; best = h; }
    }
    return best;
}
static void end_hunt(const char *how, PlayerNote *p, int hp) {
    say(how, 0, p->v[0], hp);
    for (Unit *u = 0; (u = next(u, OWN, ARMY)) != 0;) if (note(u)->v[0] == 0) release(u);
    p->v[0] = 0; p->v[6] = frame() + 40;
}
static void hunt() {
    PlayerNote *p = player_note();
    Unit *e = unit(p->v[0]);
    if (p->v[0] == 0) {
        float best;
        if (frame() < p->v[6]) return;
        e = find_prey(&best);
        if (e == 0) return;
        p->v[0] = e->id; p->v[1] = p->v[2] = frame(); p->v[3] = whole(e->x); p->v[4] = whole(e->y);
        say("hunt", e, whole(best * 100), whole(e->hp));
    }
    if (e == 0) { if (frame() - p->v[2] > 10) end_hunt("prey_gone", p, 0); return; }
    p->v[2] = frame();
    int seconds = (frame() - p->v[1]) / 5;
    if (seconds > (e->speed < 10 ? 3 * CHASE : CHASE)) { end_hunt("too_long", p, whole(e->hp)); return; }
    if (distance(e, (float)p->v[3], (float)p->v[4]) > FAR_CHASE) { end_hunt("got_away", p, whole(e->hp)); return; }
    if (strength(e->x, e->y, 300, ENEMY) > 2 * strength(e->x, e->y, 350, FRIEND)) { end_hunt("too_many", p, whole(e->hp)); return; }
    float open = 2 * e->hp;                                  // the rest hold the line
    for (Unit *u = 0; (u = next(u, OWN, ARMY)) != 0;) {
        if (note(u)->v[0]) continue;                         // casting
        if (u->kind & HERO && u->health > 0.3f)
            for (int i = 0; i < SPELL_COUNT && note(u)->v[0] == 0; ++i)
                if (SPELLS[i].hunts && distance(u, e) <= SPELLS[i].range + 80 && castable(u, &SPELLS[i]) && begin(u, i, e, "at_prey", hit(u, &SPELLS[i], e))) go_on(u);
        if (note(u)->v[0] || open <= 0 || !can_help(u, e) || !claim(u, 2)) continue;
        open -= blows(u, e, slow(e));
        attack(u, e);
    }
}

// ---- Each hero by himself
static float inside(float distance, float radius) { float part = (radius + 45 - distance) / 90; return part < 0 ? 0 : part > 1 ? 1 : part; }   // how much of a battalion, some 90 across
static void cast_alone(Unit *u) {
    enum { MOST = 100 };
    Unit *near[MOST], *aim = 0;
    float value[MOST], most = 0;
    int spell = 0, ready = 0;
    Note *n = note(u);
    if (frame() < n->v[3] || nearest(u->x, u->y, 400, ENEMY, ARMY) == 0) { n->v[1] = 0; return; }
    if (n->v[1] == 0) n->v[1] = frame();
    float patience = 100.0f / (100 + frame() - n->v[1]);     // the longer he waits in a fight, the less it takes
    if (patience < 0.5f) patience = 0.5f;
    for (int i = 0; i < SPELL_COUNT; ++i) {
        const Spell *s = &SPELLS[i];
        if (!castable(u, s)) continue;
        ready = 1;
        int count = 0, a, b;
        for (Unit *e = 0; count < MOST && (e = next(e, ENEMY, ARMY)) != 0;) {
            if (!prey(e) || distance(u, e) > s->range + s->radius + 60 || (e->kind & FLYER && s->shape != ONE)) continue;
            near[count] = e; value[count++] = hunt_worth(u, s, e);
        }
        int self = s->shape == MELEE || s->shape == AROUND;
        if (s->shape == MELEE && !u->fighting) continue;
        for (a = 0; a < count; ++a) {
            Unit *t = near[a];
            float gold = 0, d = distance(u, t), fx = u->x, fy = u->y;
            if (!self && d > s->range + 60) continue;
            if (s->shape == CONE && d > 70) { fx = t->x + (u->x - t->x) * 70 / d; fy = t->y + (u->y - t->y) * 70 / d; }   // where he will stand
            for (b = 0; b < count; ++b) {
                Unit *e = near[b];
                if (s->shape == ONE) { if (b == a) gold += value[b]; continue; }
                float part = self ? inside(distance(u, e), s->radius) : inside(distance(t, e), s->radius);
                if (s->shape == CONE) {                      // 75 degrees wide
                    float ex = e->x - fx, ey = e->y - fy, tx = t->x - fx, ty = t->y - fy;
                    part = ex * tx + ey * ty > 0.79f * root((ex * ex + ey * ey) * (tx * tx + ty * ty)) || b == a ? inside(distance(e, fx, fy), s->radius) : 0;
                }
                gold += value[b] * e->men * part;
            }
            gold /= s->least * patience;
            if (gold > most) { most = gold; aim = self ? u : t; spell = i; }
            if (self) break;
        }
    }
    if (!ready) n->v[1] = 0;
    else if (most >= 1 && begin(u, spell, aim, "alone", most * SPELLS[spell].least * patience)) go_on(u);
}
static void hunters() {
    Unit *u;
    for (u = 0; (u = next(u, OWN, HERO)) != 0;) {
        for (int i = 0; i < SPELL_COUNT; ++i) if (SPELLS[i].rule && named(u, SPELLS[i].hero) && !flag(SPELLS[i].rule)) set_flag(SPELLS[i].rule, 1);
        if (note(u)->v[0]) go_on(u);
    }
    hunt();
    for (u = 0; (u = next(u, OWN, HERO)) != 0;) if (note(u)->v[0] == 0 && u->health > 0.3f && !u->inside) cast_alone(u);
    quiet_others();
}

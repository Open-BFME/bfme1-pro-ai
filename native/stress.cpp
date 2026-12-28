// stress.cpp: only in the headless test runner, with BFME_STRESS=1. Beasts, an eagle and trolls grab men who are still walking out of a hall
// that the grab will break: the case in which a battalion used to take in a man whom somebody else was just lifting (native/fixes.cpp).
// Everybody has money, so the halls are built and used again and again. BFME_STRESS=combine: two battalions of archers at a time are ordered,
// as a player orders them, to combine with the same battalion of soldiers and arrive together (needs a human who does nothing: the AI would
// use the battalions itself). Not a game: units appear out of nothing.
namespace stress {
struct FILE;
typedef unsigned char *Ptr;
enum { ID = 0x74, MADE_BY = 0x78, STATUS = 0x90, UNDER_CONSTRUCTION = 4, BODY = 0x200, AI = 0x204, HELD_BY = 0x214, TEAM = 0x23C, GRABBERS = 6, PLAYERS = 16, NEAR = 250 };
static const char *const NAMES[GRABBERS] = {"MordorWitchKingOnFellBeast", "MordorFellBeast", "GondorGwaihir", "MordorFellBeast", "MordorMountainTroll", "MordorCaveTroll"};
static struct { int id, victim, since; float at[3]; } s_grabber[PLAYERS][GRABBERS];
static int s_on = -1, s_sent, s_lifted;
static FILE *s_log;

struct Text {                                                // an AsciiString for one call
    Ptr buffer;
    Text(const char *s) : buffer(0) { ENGINE(void, (void *, void *, const char *), 0x00061BF0)(&buffer, 0, s); }
    ~Text() { ENGINE(void, (void *), 0x00887940)(&buffer); }
};
static Ptr find(int id) { return id ? ENGINE(Ptr, (void *, void *, int), 0x0009A510)(TheGameLogic, 0, id) : 0; }
static Ptr player_of(Ptr o) { return PTR(o, TEAM) ? ENGINE(Ptr, (void *), 0x001BE3F0)(o) : 0; }
static int is(Ptr o, int kind) { Ptr t = PTR(o, 4); while (PTR(t, 4)) t = PTR(t, 4); return I(t + 0xC8, kind / 32 * 4) >> (kind & 31) & 1; }
static int alive(Ptr o) { return o && !(B(o, 0x344) & 1) && !(I(o, STATUS) & 1); }
static float apart(Ptr a, Ptr b) { float x = F(a, 0x38) - F(b, 0x38), y = F(a, 0x3C) - F(b, 0x3C); return x * x + y * y; }
static Ptr standing_team(Ptr player) { return PTR(player, 0x230); }

static Ptr make(const char *what, Ptr player, float x, float y) {
    Text name(what);
    Ptr type = ENGINE(Ptr, (void *, void *, void *), 0x00137E80)(G(0x012EF1D8), 0, &name);
    int none[4] = {0, 0, 0, 0};
    float at[3] = {x, y, 0};
    Ptr o = ENGINE(Ptr, (void *, void *, Ptr, Ptr, void *, int), 0x00138520)(G(0x012EF1D8), 0, type, standing_team(player), none, 0);
    ENGINE(void, (void *, void *, float *), 0x00132CE0)(o, 0, at);
    ENGINE(void, (void *), 0x001BDEA0)(o);                   // onObjectCreated: its men
    return o;
}
static void combine() {
    enum { TRIPLES = 6, MADE = 100, SENT = 300, KEEP = 28 };
    static int s_unit[TRIPLES][3];
    int now = I(TheGameLogic, 0x3C) % 400;
    for (int i = 0; i < TRIPLES; ++i) {
        if (now == MADE) {
            Ptr keep = PTR(TheGameLogic, 0xA8), player = 0;
            while (keep && !(is(keep, KEEP) && (player = player_of(keep)) != 0 && I(player, 0x4C) && PTR(player, 0x220) == 0)) keep = PTR(keep, 0x88);
            if (keep == 0) return;
            float x = F(keep, 0x38) + 150 + 130 * (i / 2), y = F(keep, 0x3C) + (i % 2 ? 170 : -170);
            s_unit[i][0] = I(make("GondorFighterHorde", player, x, y), ID);
            s_unit[i][1] = I(make("GondorArcherHorde", player, x + 30, y), ID);
            s_unit[i][2] = I(make("GondorArcherHorde", player, x - 30, y), ID);
        }
        Ptr u[3];
        for (int k = 0; k < 3; ++k) u[k] = find(s_unit[i][k]);
        if (now == SENT && alive(u[0]) && alive(u[1]) && alive(u[2])) {
            ++s_sent;
            for (int k = 1; k < 3; ++k) ENGINE(void, (void *, void *, Ptr, int), 0x00152C20)(PTR(u[k], AI) + 0x20, 0, u[0], 0);
        }
    }
}
static void send(Ptr player, Ptr man) {
    int p = I(player, 0x24), n = I(man, ID) / 2 % GRABBERS, now = I(TheGameLogic, 0x3C);
    Ptr g = find(s_grabber[p][n].id);
    if (!alive(g)) {
        g = make(NAMES[n], player, F(man, 0x38) + 90, F(man, 0x3C) + 60);
        s_grabber[p][n].id = I(g, ID); s_grabber[p][n].victim = 0;
    }
    if (s_grabber[p][n].victim == I(man, ID) && now - s_grabber[p][n].since < 50) {      // he waits for it
        ENGINE(void, (void *, void *, float *), 0x00132CE0)(man, 0, s_grabber[p][n].at);
        return;
    }
    if (alive(find(s_grabber[p][n].victim)) && now - s_grabber[p][n].since < 50) return;
    s_grabber[p][n].victim = I(man, ID); s_grabber[p][n].since = now; ++s_sent;
    for (int i = 0; i < 3; ++i) s_grabber[p][n].at[i] = F(man, 0x38 + 4 * i);
    ENGINE(void, (void *, void *, void *, int, int), 0x001535A0)(PTR(g, AI) + 0x20, 0, man, 0x7FFFFFFF, 1);     // AICommandInterface: attack, as a script orders it
}
extern "C" __declspec(dllexport) void __cdecl stress_frame() {
    enum { STRUCTURE = 7, INFANTRY = 8, CAVALRY = 9, BATTALION = 108 };
    const char *what = s_on ? c_getenv("BFME_STRESS") : 0;
    if (s_on < 0) s_on = what != 0;
    if (!s_on || I(TheGameLogic, 0x3C) < 50) return;
    int players = I(ThePlayerList, 0x10);
    for (int i = 0; i < PLAYERS * GRABBERS; ++i) { Ptr v = find(s_grabber[0][i].victim); if (v && PTR(v, HELD_BY) && I(PTR(v, HELD_BY), ID) == s_grabber[0][i].id) { ++s_lifted; s_grabber[0][i].victim = 0; } }
    if (I(TheGameLogic, 0x3C) % 250 == 0) {
        if (s_log == 0) s_log = c_fopen(c_getenv("BFME_LOG"), "a");
        c_fprintf(s_log, "{\"ev\":\"lists\",\"f\":%d,\"sent\":%d,\"lifted\":%d}\n", I(TheGameLogic, 0x3C), s_sent, s_lifted); c_fflush(s_log);
    }
    for (int p = 0; p < players; ++p) { Ptr player = PTR(ThePlayerList, 0x14 + p * 4); if (I(player, 0x4C) && I(player, 0x4C) < 5000) I(player, 0x4C) = 5000; }
    if (*what == 'c') { combine(); return; }
    for (Ptr hall = PTR(TheGameLogic, 0xA8); hall; hall = PTR(hall, 0x88))
        if (is(hall, STRUCTURE) && alive(hall) && F(PTR(hall, BODY), 8) == 1) F(PTR(hall, BODY), 8) = F(PTR(hall, BODY), 0x10);      // sound again until the next man comes out
    for (Ptr man = PTR(TheGameLogic, 0xA8); man; man = PTR(man, 0x88)) {
        if (!alive(man) || PTR(man, HELD_BY) || !(is(man, INFANTRY) || is(man, CAVALRY)) || is(man, BATTALION)) continue;
        Ptr battalion = find(I(man, MADE_BY)), mine = player_of(man);
        if (!alive(battalion) || !is(battalion, BATTALION) || !(I(battalion, STATUS) & UNDER_CONSTRUCTION) || mine == 0) continue;
        for (Ptr hall = PTR(TheGameLogic, 0xA8); hall; hall = PTR(hall, 0x88))
            if (is(hall, STRUCTURE) && alive(hall) && player_of(hall) == mine && apart(hall, man) < NEAR * NEAR && F(PTR(hall, BODY), 8) > 1 && !is(hall, 28)) F(PTR(hall, BODY), 8) = 1;   // not the keep
        for (int p = 0; p < players; ++p) {
            Ptr player = PTR(ThePlayerList, 0x14 + p * 4), enemy = standing_team(player);
            if (enemy && I(player, 0x4C) && ENGINE(int, (void *, void *, Ptr), 0x000D19C0)(mine, 0, enemy) == 0) { send(player, man); break; }
        }
    }
}
}

// check.cpp: only in the headless test runner. With BFME_LISTS=1 it looks at every container (battalion, beast, tower, tunnel) after every
// frame: each man it lists must exist, be alive and name this container as his holder; each object's team must exist; and nobody may be immortal
// without being in his last rage. A line
// {"ev":"lists",...} in BFME_LOG for each fault, for each case that fixes.cpp repairs, and a count every 50 seconds. It only reads.
namespace check {
struct FILE;
typedef unsigned char *Ptr;
#define AT(p, o) (*(Ptr *)((Ptr)(p) + (o)))
#define NUM(p, o) (*(int *)((Ptr)(p) + (o)))
enum { ID = 0x74, NEXT = 0x88, STATUS = 0x90, CONTAIN = 0x1FC, HELD_BY = 0x214, FLAGS = 0x344, LIST = 0x18 /* in the contain interface */, LIVE = 32768, TOLD = 256 };
static Ptr s_live[LIVE];
static struct { int owner, man; const char *what; } s_told[TOLD];
static int s_told_count, s_on, s_last, s_frames, s_men, s_battalions, s_empty;
static FILE *s_log;

static int frame() { return NUM(TheGameLogic, 0x3C); }
static const char *name(Ptr o) { Ptr t = AT(o, 4) ? AT(AT(o, 4), 0x20) : 0; return t ? (const char *)t + 8 : "?"; }
static int battalion(Ptr contain) { return VIRTUAL(Ptr, (void *), contain, 0x68)(contain) != 0; }
static int on() {
    int now = frame();
    if (s_log == 0) {
        const char *wanted = c_getenv("BFME_LISTS"), *log = c_getenv("BFME_LOG");
        if (wanted && log) s_log = c_fopen(log, "a");
        s_on = s_log != 0;
        if (!s_on) s_log = (FILE *)1;                         // asked once
    }
    if (now < s_last) s_told_count = s_frames = 0;            // a new match
    s_last = now;
    return s_on;
}
static void tell(const char *what, Ptr owner, Ptr man, int man_id, Ptr other) {
    for (int i = 0; i < s_told_count; ++i) if (s_told[i].owner == NUM(owner, ID) && s_told[i].man == man_id && s_told[i].what == what) return;
    if (s_told_count < TOLD) { s_told[s_told_count].owner = NUM(owner, ID); s_told[s_told_count].man = man_id; s_told[s_told_count++].what = what; }
    c_fprintf(s_log, "{\"ev\":\"lists\",\"f\":%d,\"why\":\"%s\",\"by\":\"%s\",\"by_id\":%d,\"man\":\"%s\",\"id\":%d,\"other\":\"%s\",\"other_id\":%d}\n",
              frame(), what, name(owner), NUM(owner, ID), man ? name(man) : "", man_id, other ? name(other) : "", other ? NUM(other, ID) : 0);
    c_fflush(s_log);
}
static unsigned slot_of(Ptr o) { unsigned i = ((unsigned)o >> 4) * 2654435761u >> 17; while (s_live[i] && s_live[i] != o) i = (i + 1) % LIVE; return i; }
static int lists(Ptr contain, Ptr man) { Ptr head = AT(contain, LIST), node = AT(head, 0); while (node != head && AT(node, 8) != man) node = AT(node, 0); return node != head; }

extern "C" __declspec(dllexport) void __cdecl check_lists() {
    if (!on()) return;
    Ptr o;
    int listed = 0;
    for (int i = 0; i < LIVE; ++i) s_live[i] = 0;
    for (o = AT(TheGameLogic, 0xA8); o; o = AT(o, NEXT)) s_live[slot_of(o)] = o;
    Ptr teams = AT(*(Ptr *)0x012ED810, 0xC);                      // TeamFactory: name -> prototype -> its teams
    for (Ptr entry = AT(teams, 8); entry != teams; entry = ((Ptr(__cdecl *)(Ptr))0x00C2B870)(entry))
        for (Ptr t = AT(AT(entry, 0x18), 0x274); t; t = ENGINE(Ptr, (void *), 0x000C8A30)(t)) s_live[slot_of(t)] = t;
    s_battalions = s_empty = 0;
    for (o = AT(TheGameLogic, 0xA8); o; o = AT(o, NEXT)) {
        Ptr contain = AT(o, CONTAIN), holder = AT(o, HELD_BY);
        if (holder && battalion(AT(holder, CONTAIN)) && !lists(AT(holder, CONTAIN), o)) tell("held by a battalion that does not list him", holder, o, NUM(o, ID), 0);
        if (contain == 0) continue;
        Ptr head = AT(contain, LIST);
        int whole = battalion(contain);
        s_battalions += whole;
        if (whole && AT(head, 0) == head && !(NUM(o, STATUS) & 0xD)) ++s_empty;
        for (Ptr node = AT(head, 0); node != head; node = AT(node, 0)) {
            Ptr man = AT(node, 8);
            if (s_live[slot_of(man)] == 0) { tell("deleted", o, 0, (int)man, 0); continue; }
            ++listed;
            if (NUM(man, STATUS) & 1) tell("destroyed", o, man, NUM(man, ID), AT(man, HELD_BY));
            else if (AT(man, HELD_BY) != o) tell(whole ? "listed by a battalion, held by another" : "listed, held by another", o, man, NUM(man, ID), AT(man, HELD_BY));
            if (whole && *(man + FLAGS) & 1) tell("dead", o, man, NUM(man, ID), 0);
        }
    }
    s_men = listed;
    for (o = AT(TheGameLogic, 0xA8); o; o = AT(o, NEXT)) {
        Ptr contain = AT(o, CONTAIN), team = contain && NUM(AT(contain, 0), 0x40) == 0x00410E42 ? AT(contain, 0xB4) : 0;
        if (team && s_live[slot_of(team)] == 0) tell("a building remembers a deleted team", o, 0, (int)team, 0);
        team = AT(o, 0x23C);
        if (team && s_live[slot_of(team)] == 0) tell("in a deleted team", o, 0, (int)team, 0);
    }
    for (o = AT(TheGameLogic, 0xA8); o; o = AT(o, NEXT)) {        // a DelayedDeathBody that takes no more damage until the last rage is over
        enum { DELAYED_DEATH = 0x010A7CF8, ARMED = 0xD1, STARTED = 0xD0, BODY = 0x200, AI = 0x204, LAST_RAGE = 45 /* AIRampageState */ };
        Ptr body = AT(o, BODY), ai = AT(o, AI), state = ai ? AT(AT(ai, 0x30), 0x1C) : 0;
        if (body == 0 || NUM(body, 0) != DELAYED_DEATH || !body[ARMED] || body[STARTED] || *(o + FLAGS) & 1) continue;
        if (state && NUM(state, 4) == LAST_RAGE) tell("last rage", o, 0, 0, 0);
        else {                                                // two frames pass between the rage and the death
            static struct { int id, frames; } s_late[256];
            int i = NUM(o, ID) & 255;
            if (s_late[i].id != NUM(o, ID)) { s_late[i].id = NUM(o, ID); s_late[i].frames = 0; }
            if (++s_late[i].frames == 10) tell("cannot die", o, 0, 0, 0);
        }
    }
    if (++s_frames % 250 == 0) { c_fprintf(s_log, "{\"ev\":\"lists\",\"f\":%d,\"frames\":%d,\"battalions\":%d,\"empty\":%d,\"men\":%d}\n", frame(), s_frames, s_battalions, s_empty, s_men); c_fflush(s_log); }
}
extern "C" __declspec(dllexport) void __cdecl check_nested(Ptr man, Ptr contain) {
    if (AT(man, HELD_BY) == 0 || !on()) return;
    tell("nested", AT(contain, -0x18), man, NUM(man, ID), AT(man, HELD_BY));
}
extern "C" __declspec(dllexport) void __cdecl check_guard(Ptr target) { if (target == 0 && on()) tell("ordered to guard nobody", AT(TheGameLogic, 0xA8), 0, frame(), 0); }
extern "C" __declspec(dllexport) void __cdecl check_added(Ptr man, Ptr contain) { if (NUM(man, STATUS) & 1 && on()) tell("a destroyed man taken in", AT(contain, -0x18), man, NUM(man, ID), 0); }
extern "C" __declspec(dllexport) void __cdecl check_combined(Ptr horde, Ptr other) {
    if (other && (NUM(other, STATUS) | NUM(AT(horde, -0xDC), STATUS)) & 1 && on()) tell("asked to combine with a destroyed one", AT(horde, -0xDC), other, NUM(other, ID), 0);
}
}

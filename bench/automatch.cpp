// automatch: start an AI-vs-AI skirmish from environment variables and log telemetry.
//   BFME_MAP   engine map path          BFME_SEED  match seed
//   BFME_SLOTS "state,template,pos,team;..." for slots 1.. (slot 0 is the local observer)
//   BFME_LOG   JSONL output path        BFME_EVERY logic frames between samples
//   BFME_EXACT_CAP  optional positive --max-frame; requires match.py to reap the process
// Built with the Open-BFME-1 cave tooling; same no-CRT rules as mods/features.
// Team-benchmark copy (fast2 levers + per-player geometry + NX marker events). Speed-lane copy. Extra env: BFME_FPSLIMIT=1 keeps the retail frame cap (reference runs).
// Extra telemetry before every sample: {"ev":"t"} process CPU time (GetProcessTimes kernel/user
// FILETIME as lo,hi), GetTickCount, engine cycles, skipped client frames; {"ev":"h"} object-state hash.
// Compile-time levers (see build.py): LEVER_CLIENT1, LEVER_BURST, LEVER_NOGC, LEVER_UMUTEX.
struct FILE;
extern "C" int _fltused = 0;
#define c_fopen (*(FILE *(__cdecl **)(const char *, const char *))0x013593BC)
#define c_fprintf (*(int(__cdecl **)(FILE *, const char *, ...))0x013593C0)
#define c_fflush (*(int(__cdecl **)(FILE *))0x013593A8)
#define c_getenv (*(char *(__cdecl **)(const char *))0x013593FC)
#define w_GetModuleHandleA (*(void *(__stdcall **)(const char *))0x01358DC8)
#define w_GetProcAddress (*(void *(__stdcall **)(void *, const char *))0x01358DD8)
#define w_GetCurrentProcess (*(void *(__stdcall **)())0x01358D70)
#define w_GetTickCount (*(unsigned(__stdcall **)())0x01358E0C)
#define w_Sleep (*(void(__stdcall **)(unsigned))0x01358F30)
#define w_ExitProcess (*(void(__stdcall **)(unsigned))0x01358D20)

#define G(addr) (*(unsigned char **)(addr))
#define TheGameLogic G(0x012F0898)
#define TheVictoryConditions G(0x012F079C)
#define ThePlayerList G(0x012ED748)
#define TheMapCache G(0x012F1594)
#define TheSkirmishGameInfo G(0x012F7094)
#define I(p, o) (*(int *)((unsigned char *)(p) + (o)))
#define B(p, o) (*((unsigned char *)(p) + (o)))
#define FN(ret, args, rva) ((ret(__fastcall *) args)(0x00400000 + (rva)))

static FILE *s_log;
static int s_locks;

#ifdef LEVER_UMUTEX
// Win32 mutexes become user-space recursive locks (the hot one is "LOTRMilesAudioManagerMutex"). Under Wine every WaitForSingleObject and
// ReleaseMutex on a mutex is a wineserver round trip, and the engine takes about 70 of them per logic
// frame on the main thread alone. build.py repoints every exe call site of the six imports below at
// umutex_iat, so the emulation is in place before the first mutex exists and no handle is ever
// locked through both paths.
#define REAL(slot, type) (*(type *)(slot))
#define w_GetCurrentThreadId (*(long(__stdcall **)())0x01358D7C)
#define w_CompareExchange (*(long(__stdcall **)(long *, long, long))0x01358E50)
#define w_TickCount (*(unsigned(__stdcall **)())0x01358E0C)
typedef unsigned(__stdcall *WaitFn)(void *, unsigned);
typedef unsigned(__stdcall *WaitManyFn)(unsigned, void **, int, unsigned);
typedef int(__stdcall *HandleFn)(void *);
typedef void *(__stdcall *CreateFn)(void *, int, const void *);
struct UMutex { void *handle; long owner; int count; };
static UMutex s_mutex[1024];
static long s_tableLock;
static void fatal() { *(int *)0 = 0; }                      // no log this early; the crash address names the cause
static UMutex *find(void *h) {
    for (int i = 0; i < 1024; ++i) if (s_mutex[i].handle == h) return &s_mutex[i];
    return 0;
}
static unsigned last_error() { unsigned e; __asm { mov eax, fs:[0x34] } __asm { mov e, eax } return e; }
static void *track(void *h, int owned, const void *name) {
    if (h == 0) return h;
    if (name != 0 && last_error() == 183) fatal();            // a second handle to one named mutex would split the lock
    while (w_CompareExchange(&s_tableLock, 1, 0) != 0) w_Sleep(0);
    UMutex *e = find(0);
    if (e == 0) fatal();
    e->owner = owned ? w_GetCurrentThreadId() : 0; e->count = owned ? 1 : 0; e->handle = h;
    s_tableLock = 0;
    return h;
}
static void *__stdcall umutex_createA(void *attr, int owned, const void *name) {
    return track(REAL(0x01358CF4, CreateFn)(attr, 0, name), owned, name);
}
static void *__stdcall umutex_createW(void *attr, int owned, const void *name) {
    return track(REAL(0x01358CF8, CreateFn)(attr, 0, name), owned, name);
}
static unsigned __stdcall umutex_wait(void *h, unsigned ms) {
    UMutex *e = h ? find(h) : 0;
    if (e == 0) return REAL(0x01358F64, WaitFn)(h, ms);
    long tid = w_GetCurrentThreadId();
    if (e->owner == tid) { ++e->count; return 0; }
    unsigned start = w_TickCount();
    for (int spins = 0; w_CompareExchange(&e->owner, tid, 0) != 0; ++spins) {
        if (ms != 0xFFFFFFFF && w_TickCount() - start >= ms) return 0x102;
        w_Sleep(spins < 2 ? 0 : 1);                           // GameResultsThread polls a held mutex with a 1 ms timeout
    }
    e->count = 1; ++s_locks;
    return 0;
}
static int __stdcall umutex_release(void *h) {
    UMutex *e = h ? find(h) : 0;
    if (e == 0) return REAL(0x01358ECC, HandleFn)(h);
    if (e->owner != w_GetCurrentThreadId()) return 0;
    if (--e->count == 0) e->owner = 0;
    return 1;
}
static int __stdcall umutex_close(void *h) {
    UMutex *e = h ? find(h) : 0;
    if (e) e->handle = 0;
    return REAL(0x01358CCC, HandleFn)(h);
}
static unsigned __stdcall umutex_waitMany(unsigned n, void **h, int all, unsigned ms) {
    for (unsigned i = 0; i < n; ++i) if (h[i] && find(h[i])) fatal();   // an emulated mutex cannot join a kernel wait
    return REAL(0x01358F60, WaitManyFn)(n, h, all, ms);
}
extern "C" __declspec(dllexport) void *umutex_iat[6] = {
    (void *)umutex_wait, (void *)umutex_release, (void *)umutex_close,
    (void *)umutex_createA, (void *)umutex_createW, (void *)umutex_waitMany};
#endif
static int s_ticks, s_started, s_last, s_ended, s_every, s_loaded, s_exact_cap;
static unsigned char s_info[0x300];

// Returning would run BURST and the next logic tick; exiting could race match.py's read/poll.
static void await_reap() {
    w_Sleep(30000);  // match.py polls every two seconds. Don't hang if the parent is gone.
    w_ExitProcess(1);
}
static void cap_error(const char *why) {
    c_fprintf(s_log, "{\"ev\":\"fatal\",\"why\":\"BFME_EXACT_CAP: %s\"}\n", why);
    c_fflush(s_log);
    await_reap();
}
static int exact_cap(const char *p) {
    if (!p) return 0;
    int frame = 0;
    if (*p == '0' || !*p) cap_error("expected a positive decimal frame");
    for (; *p; ++p) {
        int digit = *p - '0';
        if (digit < 0 || digit > 9 || frame > (2147483647 - digit) / 10) cap_error("invalid frame or overflow");
        frame = frame * 10 + digit;
    }
    return frame;
}

static int number(const char *&p) {
    int sign = 1, v = 0;
    if (*p == '-') { sign = -1; ++p; }
    while (*p >= '0' && *p <= '9') v = v * 10 + (*p++ - '0');
    if (*p == ',' || *p == ';') ++p;
    return v * sign;
}
static int envint(const char *name) { const char *p = c_getenv(name); return number(p); }

static void set_slot(int index, int state, int tmpl, int pos, int team) {
    int connect[2] = {0, 0};
    unsigned short wide[2] = {(unsigned short)('A' + index), 0};
    void *name = 0;
    FN(void, (void *, void *, const unsigned short *), 0x00083470)(&name, 0, wide);
    unsigned char *slot = *(unsigned char **)(s_info + 0x14 + index * 4);
    FN(void, (void *, void *, int, void *, void *), 0x0061F210)(slot, 0, state, name, connect);
    B(slot, 8) = 1; B(slot, 9) = 1;                          // accepted, has map
    I(slot, 0x0C) = index; I(slot, 0x10) = pos;
    I(slot, 0x14) = tmpl; I(slot, 0x18) = team;
}

static void dump(const char *when) {
    c_fprintf(s_log, "{\"ev\":\"slots\",\"when\":\"%s\",\"d\":[", when);
    for (int i = 0; i < 8; ++i) {
        unsigned char *slot = *(unsigned char **)(s_info + 0x14 + i * 4);
        c_fprintf(s_log, "%s[%d,%d,%d,%d,%d]", i ? "," : "", I(slot, 4), I(slot, 0xC), I(slot, 0x10), I(slot, 0x14), I(slot, 0x18));
    }
    c_fprintf(s_log, "]}\n");
    c_fflush(s_log);
}

static void start_match() {
    FN(void, (void *), 0x00075C10)(s_info);                  // SkirmishGameInfo ctor
    FN(void, (void *), 0x0061E850)(s_info);                  // enterGame (also resets the slots)
    FN(void, (void *), 0x0061F520)(s_info);                  // clearSlotList
    const char *p = c_getenv("BFME_SLOTS");
    // BFME_NOOBS: all eight slots are AIs and nobody is local (needed for 4v4; the game has eight slots)
    int i0 = c_getenv("BFME_NOOBS") ? 0 : 1;
    if (i0) set_slot(0, 5, -2, -1, -1);
    for (int i = i0; *p != 0; ++i) {
        int state = number(p), tmpl = number(p), pos = number(p), team = number(p);
        set_slot(i, state, tmpl, pos, team);
    }
    void *map = 0;
    FN(void, (void *, void *, const char *), 0x00061BF0)(&map, 0, c_getenv("BFME_MAP"));
    FN(void, (void *, void *, void *), 0x00620510)(s_info, 0, map);
    I(s_info, 0x4C) = envint("BFME_SEED");
    TheSkirmishGameInfo = s_info;
    if (!c_getenv("BFME_FPSLIMIT")) B(G(0x012ED5C8), 0x1E) = 0; // useFpsLimit
    c_fprintf(s_log, "{\"ev\":\"templates\",\"sides\":[");
    for (int t = 0;; ++t) {
        unsigned char *pt = FN(unsigned char *, (void *, void *, int), 0x000E1410)(G(0x012ED750), 0, t);
        if (pt == 0) break;
        unsigned char *side = *(unsigned char **)(pt + 8);
        c_fprintf(s_log, "%s\"%s\"", t ? "," : "", side ? (const char *)(side + 8) : "");
    }
    c_fprintf(s_log, "]}\n");
    c_fprintf(s_log, "{\"ev\":\"launch\",\"seed\":%d,\"mapmask\":%d}\n", I(s_info, 0x4C), I(s_info, 0x48));
    dump("pre");
    ((void(__cdecl *)())(0x00400000 + 0x00579810))();        // reallyDoStart
    dump("post");
}

static int sum32(unsigned char *base) {
    int total = 0;
    for (int i = 0; i < 32; ++i) total += I(base, i * 4);
    return total;
}

typedef unsigned char *Ptr;
static const char *name_of(Ptr obj) { Ptr n = *(Ptr *)(*(Ptr *)(obj + 4) + 0x20); return n ? (const char *)(n + 8) : ""; }
static int kind(Ptr obj, int k) { return FN(unsigned char, (void *, void *, int), 0x000A2CF0)(obj, 0, k); }
static Ptr owner(Ptr obj) { return *(Ptr *)(obj + 0x23C) ? FN(Ptr, (void *), 0x001BE3F0)(obj) : 0; }
static int has(const char *s, const char *w) {
    for (; *s; ++s) { int i = 0; while (w[i] && s[i] == w[i]) ++i; if (!w[i]) return 1; }
    return 0;
}
static int is_summon(const char *n) {
    return has(n, "MordorBalrog") || has(n, "OathbreakerHorde") || has(n, "_Summoned") || has(n, "NXPushSignal") || has(n, "NXJoinSignal");
}
// one line per summoned unit: how far the nearest enemy unit is and how many of each side are within 400
static void summon_event(Ptr obj, Ptr own) {
    float x = *(float *)(obj + 0x38), y = *(float *)(obj + 0x3C), best = 1e12f;
    int foes = 0, friends = 0;
    for (Ptr o = *(Ptr *)(TheGameLogic + 0xA8); o; o = *(Ptr *)(o + 0x88)) {
        Ptr pl = owner(o);
        if (pl == 0 || o == obj || kind(o, 7) || !(kind(o, 8) || kind(o, 9) || kind(o, 10))) continue;
        Ptr pn = *(Ptr *)(pl + 0x1C);
        if (pn == 0 || !has((const char *)(pn + 8), "Player_")) continue;
        float dx = *(float *)(o + 0x38) - x, dy = *(float *)(o + 0x3C) - y, d = dx * dx + dy * dy;
        if (pl == own) { if (d < 160000.0f && !is_summon(name_of(o))) ++friends; continue; }
        if (d < 160000.0f) ++foes;
        if (d < best) best = d;
    }
    c_fprintf(s_log, "{\"ev\":\"summon\",\"f\":%d,\"what\":\"%s\",\"player\":%d,\"x\":%.0f,\"y\":%.0f,\"enemyDistSq\":%.0f,\"foes400\":%d,\"friends400\":%d}\n",
              I(TheGameLogic, 0x3C), name_of(obj), I(own, 0x24), (double)x, (double)y, (double)best, foes, friends);
    c_fflush(s_log);
}
static int s_maxid;
static void watch_new_objects() {
    int top = s_maxid;
    for (Ptr o = *(Ptr *)(TheGameLogic + 0xA8); o; o = *(Ptr *)(o + 0x88)) {
        int id = I(o, 0x74);
        if (id <= s_maxid || id > 50000000) continue;      // one engine object carries id 99999999
        if (id > top) top = id;
        const char *nm = name_of(o);
        if (!s_maxid || !owner(o)) continue;
        // AI-mod marker objects double as an event log
        if (nm[0] == 'N' && nm[1] == 'X') { c_fprintf(s_log, "{\"ev\":\"nx\",\"f\":%d,\"what\":\"%s\",\"player\":%d}\n", I(TheGameLogic, 0x3C), nm, I(owner(o), 0x24)); c_fflush(s_log); }
        else if (is_summon(nm)) summon_event(o, owner(o));
    }
    s_maxid = top;
}
static void dump_templates() {
    for (Ptr t = *(Ptr *)(G(0x012EF1D8) + 8); t; t = *(Ptr *)(t + 0x38C)) {
        Ptr n = *(Ptr *)(t + 0x20);
        c_fprintf(s_log, "T %d %s\n", *(unsigned short *)(t + 0x478), n ? (const char *)(n + 8) : "");
    }
    c_fflush(s_log);
}

// living field units and, per upgrade bit, how many of them carry it
static void army(Ptr pl) {
    int bits[192], units = 0, heroes = 0, b, first = 1;
    for (b = 0; b < 192; ++b) bits[b] = 0;
    for (Ptr o = *(Ptr *)(TheGameLogic + 0xA8); o; o = *(Ptr *)(o + 0x88)) {
        if (owner(o) != pl || kind(o, 7) || !(kind(o, 8) || kind(o, 9) || kind(o, 10))) continue;
        ++units;
        if (kind(o, 89)) ++heroes;
        for (b = 0; b < 192; ++b) if (I(o, 0x224 + (b >> 5) * 4) & (1 << (b & 31))) ++bits[b];
    }
    c_fprintf(s_log, ",\"units\":%d,\"heroes\":%d,\"up\":{", units, heroes);
    for (b = 0; b < 192; ++b) if (bits[b]) { c_fprintf(s_log, "%s\"%d\":%d", first ? "" : ",", b, bits[b]); first = 0; }
    c_fprintf(s_log, "}");
}

// everything alive, by name, plus the id range the watcher sees
static void census() {
    int ids[2] = {0, 0}, n = 0;
    c_fprintf(s_log, "{\"ev\":\"census\",\"f\":%d,\"names\":[", I(TheGameLogic, 0x3C));
    for (Ptr o = *(Ptr *)(TheGameLogic + 0xA8); o; o = *(Ptr *)(o + 0x88)) {
        if (n++ == 0) ids[0] = I(o, 0x74);
        ids[1] = I(o, 0x74);
        Ptr pl = owner(o);
        if (pl && I(pl, 0x220)) c_fprintf(s_log, "%s\"%d:%s\"", n == 1 ? "" : ",", I(pl, 0x24), name_of(o));
        else if (n == 1) c_fprintf(s_log, "\"-\"");
    }
    c_fprintf(s_log, "],\"n\":%d,\"headid\":%d,\"tailid\":%d,\"maxid\":%d}\n", n, ids[0], ids[1], s_maxid);
}

typedef int(__stdcall *ProcessTimes)(void *, unsigned *, unsigned *, unsigned *, unsigned *);
static ProcessTimes s_times;
static void timing(int frame) {
    unsigned t[8], hash = 2166136261u;
    int n = 0;
    if (!s_times(w_GetCurrentProcess(), t, t + 2, t + 4, t + 6)) t[4] = t[5] = t[6] = t[7] = 0xFFFFFFFF;
    c_fprintf(s_log, "{\"ev\":\"t\",\"f\":%d,\"k\":[%u,%u],\"u\":[%u,%u],\"tick\":%u,\"cyc\":%d,\"skips\":%d,\"locks\":%d}\n",
              frame, t[4], t[5], t[6], t[7], w_GetTickCount(), s_ticks, I(0x012ED504, 0), s_locks);
    for (Ptr o = *(Ptr *)(TheGameLogic + 0xA8); o; o = *(Ptr *)(o + 0x88), ++n) {
        hash = (hash ^ (unsigned)I(o, 0x74)) * 16777619u;
        hash = (hash ^ (unsigned)I(o, 0x38)) * 16777619u;   // x and y as raw float bits
        hash = (hash ^ (unsigned)I(o, 0x3C)) * 16777619u;
    }
    c_fprintf(s_log, "{\"ev\":\"h\",\"f\":%d,\"n\":%d,\"h\":%u}\n", frame, n, hash);
    c_fflush(s_log);
}

// per player: centroid of its structures, and how many of its field units stand within 900 of each player's centroid
enum { MAXP = 16 };
static float g_bx[MAXP], g_by[MAXP];
static int g_bn[MAXP], g_near[MAXP][MAXP];
static int pidx(Ptr pl) { int i = I(pl, 0x24); if (i < 0 || i >= MAXP) *(int *)0 = 0; return i; }
static void geometry() {
    int i, j;
    for (i = 0; i < MAXP; ++i) { g_bx[i] = g_by[i] = 0; g_bn[i] = 0; for (j = 0; j < MAXP; ++j) g_near[i][j] = 0; }
    for (Ptr o = *(Ptr *)(TheGameLogic + 0xA8); o; o = *(Ptr *)(o + 0x88)) {
        Ptr pl = owner(o);
        if (pl == 0 || !kind(o, 7) || !kind(o, 37)) continue;          // structures that count for victory
        i = pidx(pl); g_bx[i] += *(float *)(o + 0x38); g_by[i] += *(float *)(o + 0x3C); ++g_bn[i];
    }
    for (i = 0; i < MAXP; ++i) if (g_bn[i]) { g_bx[i] /= g_bn[i]; g_by[i] /= g_bn[i]; }
    for (Ptr o = *(Ptr *)(TheGameLogic + 0xA8); o; o = *(Ptr *)(o + 0x88)) {
        Ptr pl = owner(o);
        if (pl == 0 || kind(o, 7) || !(kind(o, 8) || kind(o, 9) || kind(o, 10))) continue;
        i = pidx(pl);
        for (j = 0; j < MAXP; ++j) {
            if (!g_bn[j]) continue;
            float dx = *(float *)(o + 0x38) - g_bx[j], dy = *(float *)(o + 0x3C) - g_by[j];
            if (dx * dx + dy * dy < 810000.0f) ++g_near[i][j];
        }
    }
}

// script counters whose name starts with "nx_", from ScriptEngine's map at +0x16040 (STLport red-black tree:
// header node, then count; node = colour, parent, left, right, key {scoped name, name}, value)
static void counters() {
    Ptr tree = G(0x012F076C) + 0x16040, header = *(Ptr *)tree, node;
    int n = I(tree, 4), first = 1;
    if (header == 0 || n < 0 || n > 200000) { c_fprintf(s_log, "{\"ev\":\"fatal\",\"why\":\"counter map\",\"n\":%d}\n", n); c_fflush(s_log); *(int *)0 = 0; }
    c_fprintf(s_log, "{\"ev\":\"c\",\"f\":%d,\"n\":%d,\"c\":{", I(TheGameLogic, 0x3C), n);
    for (node = *(Ptr *)(header + 8); node != header;) {
        Ptr scoped = *(Ptr *)(node + 0x10), name = *(Ptr *)(node + 0x14);
        if (name && name[8] == 'n' && name[9] == 'x' && name[10] == '_') {
            c_fprintf(s_log, "%s\"%s|%s\":%d", first ? "" : ",", scoped ? (const char *)(scoped + 8) : "", (const char *)(name + 8), I(node, 0x18));
            first = 0;
        }
        if (*(Ptr *)(node + 0xC)) { node = *(Ptr *)(node + 0xC); while (*(Ptr *)(node + 8)) node = *(Ptr *)(node + 8); }
        else { Ptr p = *(Ptr *)(node + 4); while (node == *(Ptr *)(p + 0xC)) { node = p; p = *(Ptr *)(p + 4); } if (*(Ptr *)(node + 0xC) != p) node = p; }
    }
    c_fprintf(s_log, "}}\n");
}

static void sample(const char *ev) {
    timing(I(TheGameLogic, 0x3C));
    if (c_getenv("BFME_CENSUS")) census();
    if (c_getenv("BFME_COUNTERS")) counters();
    int count = I(ThePlayerList, 0x10);
    geometry();
    c_fprintf(s_log, "{\"ev\":\"%s\",\"f\":%d,\"vcend\":%d,\"p\":[", ev, I(TheGameLogic, 0x3C),
              I(TheVictoryConditions, 0x98));
    for (int i = 0; i < count; ++i) {
        unsigned char *pl = *(unsigned char **)(ThePlayerList + 0x14 + i * 4);
        unsigned char *sk = pl + 0x348;
        const char *name = *(unsigned *)(pl + 0x1C) ? (const char *)(*(unsigned *)(pl + 0x1C) + 8) : "";
        const char *side = *(unsigned *)(pl + 0x28) ? (const char *)(*(unsigned *)(pl + 0x28) + 8) : "";
        c_fprintf(s_log,
            "%s{\"n\":\"%s\",\"side\":\"%s\",\"money\":%d,\"rank\":%d,\"skill\":%d,\"spp\":%d,\"dead\":%d,"
            "\"earned\":%d,\"spent\":%d,\"built\":%d,\"lost\":%d,\"killed\":%d,"
            "\"bbuilt\":%d,\"blost\":%d,\"bkilled\":%d",
            i ? "," : "", name, side, I(pl, 0x4C), I(pl, 0x258), I(pl, 0x25C), I(pl, 0x264), I(pl, 0x680),
            I(sk, 0x04), I(sk, 0x08), I(sk, 0x8C), I(sk, 0x90), sum32(sk + 0x0C),
            I(sk, 0x114), I(sk, 0x118), sum32(sk + 0x94));
        army(pl);
        int me = pidx(pl);
        c_fprintf(s_log, ",\"i\":%d,\"base\":[%.0f,%.0f],\"near\":[", me, (double)g_bx[me], (double)g_by[me]);
        for (int k = 0; k < count; ++k) c_fprintf(s_log, "%s%d", k ? "," : "", g_near[me][k]);
        c_fprintf(s_log, "]}");
    }
    if (s_exact_cap) c_fprintf(s_log, "],\"exact_cap\":%d}\n", s_exact_cap);
    else c_fprintf(s_log, "]}\n");
    c_fflush(s_log);
}

// Levers act only once the match is running; loading and the first frames stay retail.
#if defined(LEVER_CLIENT1) || defined(LEVER_NOGC) || defined(LEVER_BURST)
static int in_match() { return s_started && !s_ended && TheGameLogic && I(TheGameLogic, 0x10C) == 2 && I(TheGameLogic, 0x3C) >= 5; }
#endif

#ifdef LEVER_CLIENT1
// Detour of GameEngine::_bfme_shouldSkipClientFrame: non-zero makes the engine take its own
// skip-client-frame path. The full client pass runs only on the cycle before logic phase 1, so
// messages posted during phases 1..6 still reach the command list before the next frame.
extern "C" __declspec(dllexport) int __cdecl lever_skip_client(void *engine) {
    return in_match() && I(engine, 0x30) != 6;
}
#endif
#ifdef LEVER_NOGC
// Detour of GameClient::update (0x004329D0): non-zero swallows the call.
extern "C" __declspec(dllexport) int __cdecl lever_no_gameclient(void *) { return in_match(); }
#endif
#ifdef LEVER_BURST
// Run logic phases 2..6 back to back right after phase 1, so one engine cycle is one logic frame.
static void burst(unsigned char *engine) {
    if (!in_match() || I(engine, 0x30) != 1) return;
    for (int phase = 2; phase <= 6; ++phase) {
        I(engine, 0x30) = phase;
        (*(void(__fastcall **)(void *, void *, int))(*(unsigned char **)engine + 0x7C))(engine, 0, phase);
    }
    *(float *)(engine + 0x38) = 1.0f;
}
#define BURST(e) burst((unsigned char *)(e))
#else
#define BURST(e) (void)(e)
#endif

static void frame_hook();
extern "C" __declspec(dllexport) void __cdecl automatch_frame(void *engine) {
    frame_hook();
    BURST(engine);
}
static void frame_hook() {
    if (TheGameLogic == 0 || TheMapCache == 0 || ThePlayerList == 0) return;
    ++s_ticks;
    if (!s_started) {
        if (s_ticks < envint("BFME_DELAY")) return;
        s_started = 1;
        s_every = envint("BFME_EVERY");
        s_log = c_fopen(c_getenv("BFME_LOG"), "a");
        s_exact_cap = exact_cap(c_getenv("BFME_EXACT_CAP"));
        s_times = (ProcessTimes)w_GetProcAddress(w_GetModuleHandleA("kernel32.dll"), "GetProcessTimes");
        if (s_times == 0) { c_fprintf(s_log, "{\"ev\":\"fatal\",\"why\":\"no GetProcessTimes\"}\n"); c_fflush(s_log); *(int *)0 = 0; }
        if (c_getenv("BFME_TEMPLATES")) dump_templates();
        timing(-1);                                          // boot timeline: engine init and shell done
        start_match();
        return;
    }
    if (s_ended || I(TheGameLogic, 0x10C) != 2) return;
    int frame = I(TheGameLogic, 0x3C);
    if (!s_loaded) { s_loaded = 1; timing(-2); }             // boot timeline: map loaded, first match cycle
    if (s_exact_cap && frame > s_exact_cap) cap_error("engine skipped requested frame");
    if (I(TheVictoryConditions, 0x98) != 0) {
        s_ended = 1;
        sample("end");
        if (s_exact_cap) await_reap();
        return;
    }
    if (frame % 5 == 0) watch_new_objects();
    if (s_exact_cap && frame == s_exact_cap) { sample("s"); await_reap(); }
    if (frame >= s_last + s_every || frame < s_last) { s_last = frame; sample("s"); }
}

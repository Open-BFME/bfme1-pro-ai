// Headless speed layer: added by speedpatch.py to any test exe that already contains the match runner.
// Name convention read by speedpatch.py:
//   r_<RVA>   replaces the game function at RVA (the game jumps here instead)
//   o_<RVA>   pointer to the original that a replacement still needs, filled in by speedpatch.py
//   c_<RVA>   receives the direct calls to RVA; the function itself stays callable
// No CRT (see docs/mods.md of Open-BFME-1). __fastcall with an unused edx stands in for thiscall.
extern "C" int _fltused = 0;
typedef unsigned char *Ptr;
#define EXPORT extern "C" __declspec(dllexport)
#define G(addr) (*(Ptr *)(addr))
#define I(p, o) (*(int *)((Ptr)(p) + (o)))
#define P(p, o) (*(Ptr *)((Ptr)(p) + (o)))
#define TheGameLogic G(0x012F0898)
#define k_Sleep (*(void(__stdcall **)(unsigned))0x01358F30)
#define k_GetCurrentThreadId (*(unsigned(__stdcall **)())0x01358D7C)
#define CODE(rva) (0x00400000 + (rva))

static int in_match() { return TheGameLogic && I(TheGameLogic, 0x10C) == 2 && I(TheGameLogic, 0x3C) >= 5; }

// ---------------------------------------------------------------- presentation that nothing in the match logic reads

static unsigned s_mainThread;
static void(__stdcall *s_sleep)(unsigned);
static void __stdcall quick_sleep(unsigned ms) {
    // Sleep(0) under Wine is three system calls (getrusage, sched_yield, getrusage) and gives the core away on a busy machine
    if (k_GetCurrentThreadId() == s_mainThread) { if (ms) s_sleep(ms); return; }
    // the sound and game-results threads look for work a thousand times a second, 3-5% of a match; they have none here
    s_sleep(ms && ms < 20 && in_match() ? 20 : ms);
}
// GameEngine::update sets its own thread priority up and down again in every cycle: two more round trips
static int(__stdcall *s_setPriority)(void *, int);
static int __stdcall quick_setPriority(void *thread, int priority) { return in_match() ? 1 : s_setPriority(thread, priority); }
extern "C" double __cdecl quick_floor(double);
extern "C" double __cdecl quick_ceil(double);
static double(__cdecl *s_floor)(double);
static double(__cdecl *s_ceil)(double);
#ifdef REFERENCE                                            // a build that only logs the checksum, to compare with
static volatile int s_levers = 0;
#else
static volatile int s_levers = 1;
#endif
// BFME_CRC=FILE: the engine's own lockstep checksum (objects, random seeds, partition, collision, shroud, taint, players, AI) every 250 frames.
// Asking for it changes how the game goes on, in every build alike: compare only games that both logged it.
struct FILE;
#define c_fopen (*(FILE *(__cdecl **)(const char *, const char *))0x013593BC)
#define c_fprintf (*(int(__cdecl **)(FILE *, const char *, ...))0x013593C0)
#define c_fflush (*(int(__cdecl **)(FILE *))0x013593A8)
#define c_getenv (*(char *(__cdecl **)(const char *))0x013593FC)
static FILE *s_crc;
static int s_crcAsked, s_crcFrame = -1;
static void log_crc() {
    if (!s_crcAsked) { s_crcAsked = 1; if (c_getenv("BFME_CRC")) s_crc = c_fopen(c_getenv("BFME_CRC"), "w"); }
    int frame = I(TheGameLogic, 0x3C);
    if (!s_crc || frame % 250 != 0 || frame == s_crcFrame) return;
    s_crcFrame = frame;
    unsigned crc = ((unsigned(__fastcall *)(Ptr, void *, void *))CODE(0x00383150))(TheGameLogic, 0, 0);
    c_fprintf(s_crc, "{\"ev\":\"h\",\"f\":%d,\"n\":0,\"h\":%u}\n", frame, crc);
#ifdef PARTS                                                // which part differs: the checksum again with all parts but one switched off
    static const char *const part[7] = {"objects", "partition", "collision", "shroud", "taint", "players", "ai"};
    static const int at[7] = {0xDC, 0xDD, 0xDE, 0xDF, 0xE0, 0xE2, 0xE3};
    for (int k = 0; k < 7; ++k) {
        int j;
        for (j = 0; j < 7; ++j) *(unsigned char *)(0x012ED400 + at[j]) = (unsigned char)(j != k);
        crc = ((unsigned(__fastcall *)(Ptr, void *, void *))CODE(0x00383150))(TheGameLogic, 0, 0);
        for (j = 0; j < 7; ++j) *(unsigned char *)(0x012ED400 + at[j]) = 0;
        c_fprintf(s_crc, "{\"ev\":\"part\",\"f\":%d,\"%s\":%u}\n", frame, part[k], crc);
    }
#endif
    c_fflush(s_crc);
}
// GameClient::update: non-zero swallows the call. Drawables, particles, camera, interface, radar, shroud display.
// It still runs now and then, because it also throws away finished effects: without it a match grows by 30 KB per frame.
#ifndef CLIENT_EVERY
#define CLIENT_EVERY 16
#endif
static int s_client;
EXPORT int __cdecl skip_gameclient(void *) {
    if (in_match()) log_crc();
    if (!s_levers) return 0;
    if (s_sleep == 0) {
        s_mainThread = k_GetCurrentThreadId();
        s_sleep = k_Sleep; k_Sleep = quick_sleep;
        s_setPriority = *(int(__stdcall **)(void *, int))0x01358F20; *(int(__stdcall **)(void *, int))0x01358F20 = quick_setPriority;
    }
    return in_match() && (++s_client & CLIENT_EVERY - 1) != 0;
}
// Win32GameEngine::serviceWindowsOS: the empty message queue costs system calls every time; look every 64th time in a match
static int s_pump;
EXPORT int __cdecl skip_pump(void *) { return s_levers && in_match() && (++s_pump & 63) != 0; }
// MilesAudioManager::update: takes and gives back the sound library's own mutex, two server round trips, with nothing to play
static int s_sound;
EXPORT int __cdecl skip_sound(void *) { return s_levers && in_match() && (++s_sound & 63) != 0; }
// Drawable::reactToTransformChange without telling the draw modules (render objects, track marks)
EXPORT void(__fastcall *o_004155A0)(Ptr, void *, int, int, int) = 0;
EXPORT void __fastcall r_004155A0(Ptr drawable, void *, int a, int b, int c) {
    if (!in_match()) { o_004155A0(drawable, 0, a, b, c); return; }
    I(drawable, 0x23C) = -1;
    drawable[0x319] = 1;
}
// Object::adjustModelConditionForWeaponStatus -> draw modules' replaceModelConditionState: loads and animates the model of the new state
EXPORT void(__fastcall *o_00411DF0)(Ptr, void *, int, int, int) = 0;
EXPORT void __fastcall r_00411DF0(Ptr drawable, void *, int a, int b, int c) { if (!in_match()) o_00411DF0(drawable, 0, a, b, c); }
// TheLargeGroupAudio->run(member): crowd-sound bookkeeping, 2-3% of a match with the sound off
EXPORT void __fastcall r_003D0F60(void *, void *, void *) {}
// Radar::refreshObjectColor
EXPORT void __fastcall r_00107A50(void *, void *, void *) {}
// shroud display callback for the local player's cells (terrain shroud texture and radar)
EXPORT void __cdecl r_001072F0(int, int, int) {}
// TerrainTextureClass::updateFlatDXT1: composes and compresses the terrain texture tile by tile while the map loads
EXPORT int __fastcall r_006D5750(void *, void *, int, int, int, int, int) { return 0; }
// D3DXCreateTextureFromFileInMemoryEx: every texture becomes 4x4 without mip levels or filtering
typedef long(__stdcall *CreateTexture)(void *, const void *, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned,
                                       unsigned, unsigned, unsigned, void *, void *, void *);
EXPORT long __stdcall c_00A02927(void *dev, const void *data, unsigned size, unsigned, unsigned, unsigned, unsigned usage, unsigned format,
                                 unsigned pool, unsigned, unsigned, unsigned key, void *info, void *palette, void *out) {
    return ((CreateTexture)CODE(0x00A02927))(dev, data, size, 4, 4, 1, usage, format, pool, 1, 1, key, info, palette, out);
}

// ---------------------------------------------------------------- the C runtime

// Wine's msvcr71 floor and ceil work on the bits step by step; the results here are the same doubles (also for -0.0)
extern "C" __declspec(naked) double __cdecl quick_floor(double) {
    __asm {
        movsd xmm0, qword ptr [esp + 4]
        cvttsd2si eax, xmm0
        lea ecx, [eax + 1]
        cmp ecx, 1                      ; 0x80000000 (out of range) and 0 go the long way round
        jle rare
    positive:
        cvtsi2sd xmm1, eax
        movsd qword ptr [esp + 4], xmm1
        fld qword ptr [esp + 4]
        ret
    rare:
        cmp eax, 0x80000000
        je slow
        test eax, eax
        je zero
        jns positive                    ; 0x7FFFFFFF
        cvtsi2sd xmm1, eax              ; negative: truncation went up unless x was whole
        ucomisd xmm1, xmm0
        je positive
        dec eax
        jmp positive
    zero:
        cmp dword ptr [esp + 8], 0      ; +0 <= x < 1
        jge positive
    slow:
        jmp dword ptr [s_floor]
    }
}
extern "C" __declspec(naked) double __cdecl quick_ceil(double) {
    __asm {
        movsd xmm0, qword ptr [esp + 4]
        cvttsd2si eax, xmm0
        cmp eax, 0x80000000
        je slow
        cvtsi2sd xmm1, eax
        ucomisd xmm1, xmm0
        jae whole
        inc eax                         ; x above the truncated value: positive with a fraction
        jo slow
        cvtsi2sd xmm1, eax
    done:
        movsd qword ptr [esp + 4], xmm1
        fld qword ptr [esp + 4]
        ret
    whole:
        test eax, eax
        jne done
        cmp dword ptr [esp + 8], 0      ; -1 < x <= -0 gives -0
        jge done
    slow:
        jmp dword ptr [s_ceil]
    }
}

// Case-blind compares of the C locale: Wine's go through a locale lookup and a table call per character
static __forceinline int lower(unsigned char c) { return c >= 'A' && c <= 'Z' ? c + 32 : c; }
static int __cdecl quick_tolower(int c) { return c >= 'A' && c <= 'Z' ? c + 32 : c; }
static int __cdecl quick_memicmp(const unsigned char *a, const unsigned char *b, unsigned n) {
    for (; n; ++a, ++b, --n) if (*a != *b) { int d = lower(*a) - lower(*b); if (d) return d; }
    return 0;
}
static int __cdecl quick_strnicmp(const unsigned char *a, const unsigned char *b, unsigned n) {
    for (; n; ++a, ++b, --n) { int d = lower(*a) - lower(*b); if (d || !*a) return d; }
    return 0;
}
static int __cdecl quick_stricmp(const unsigned char *a, const unsigned char *b) { return quick_strnicmp(a, b, 0xFFFFFFFF); }
#define SLOT(address) (*(void **)(address))
EXPORT void __cdecl early() {
    *(void **)&s_floor = SLOT(0x013593B8); SLOT(0x013593B8) = (void *)quick_floor;
    *(void **)&s_ceil = SLOT(0x01359394); SLOT(0x01359394) = (void *)quick_ceil;
    SLOT(0x01359310) = (void *)quick_memicmp;
    SLOT(0x01359348) = (void *)quick_strnicmp;
    SLOT(0x013594FC) = (void *)quick_tolower;
    SLOT(0x0135933C) = (void *)quick_stricmp;
}

// ---------------------------------------------------------------- strings and memory

// StringBase<char>'s copy, assignment and release each take one critical section, together the only users of it, around one
// increment or decrement of the reference count
EXPORT __declspec(naked) void r_00887B60() {
    __asm {
        mov edx, [esp + 4]
        mov edx, [edx]
        mov [ecx], edx
        test edx, edx
        je done
        lock inc dword ptr [edx]
    done:
        mov eax, ecx
        ret 4
    }
}
EXPORT __declspec(naked) void r_00887940() {
    __asm {
        mov eax, [ecx]
        test eax, eax
        je done
        mov dword ptr [ecx], 0
        lock dec dword ptr [eax]
        jne done
        push eax
        call dword ptr ds:[0x013593D4]
        add esp, 4
    done:
        ret
    }
}
EXPORT __declspec(naked) void r_00887C90() {
    __asm {
        push esi
        push edi
        mov esi, ecx
        mov edi, [esp + 12]
        cmp edi, esi
        je done
        call r_00887940
        mov eax, [edi]
        mov [esi], eax
        test eax, eax
        je done
        lock inc dword ptr [eax]
    done:
        pop edi
        pop esi
        ret 4
    }
}
// STLport's node allocator: same free lists and the same spin lock, without five calls per lock
#define NODE_LOCK 0x0130B254
static __forceinline int xchg(volatile int *at, int value) { __asm { mov ecx, at } __asm { mov eax, value } __asm { xchg eax, [ecx] } }
static void node_lock() { while (xchg((volatile int *)NODE_LOCK, 1)) (s_sleep ? s_sleep : k_Sleep)(0); }
EXPORT void *__cdecl r_0082E540(unsigned n) {
    Ptr *list = (Ptr *)0x0130B1C0 + ((n - 1) >> 3);
    node_lock();
    Ptr result = *list;
    if (result) *list = *(Ptr *)result;
    else result = ((Ptr(__cdecl *)(unsigned))CODE(0x0082C920))(n);
    *(volatile int *)NODE_LOCK = 0;
    return result;
}
EXPORT void __cdecl r_0082E5F0(void *p, unsigned n) {
    Ptr *list = (Ptr *)0x0130B1C0 + ((n - 1) >> 3);
    node_lock();
    *(Ptr *)p = *list; *list = (Ptr)p;
    *(volatile int *)NODE_LOCK = 0;
}

// ---------------------------------------------------------------- hot game logic, same results

// bitset<304> test: (this & high) empty and (~this & low) empty
EXPORT int __fastcall r_003CE620(unsigned *self, void *, unsigned *low, unsigned *high) {
    for (int i = 0; i < 9; ++i) if ((self[i] & high[i]) | (~self[i] & low[i])) return 0;
    return ((self[9] & high[9]) | (~self[9] & low[9] & 0xFFFF)) == 0;
}
// AI::destroyGroup: most groups die right after they were made, at the end of the list, so look from there
EXPORT void __fastcall r_0014BC40(Ptr ai, void *, Ptr group) {
    Ptr end = P(ai, 0x10), node = P(end, 4);
    while (node != end && P(node, 8) != group) node = P(node, 4);
    if (node == end) return;
    P(P(node, 4), 0) = P(node, 0);
    P(P(node, 0), 4) = P(node, 4);
    r_0082E5F0(node, 12);
    if (group) (*(void(__fastcall **)(void *, void *, int))P(group, 0))(group, 0, 1);
}
// AttributeModifierPoolUpdate::isModifierActive
EXPORT int __fastcall r_00368B80(Ptr self, void *, unsigned frame, unsigned *entry) {
    if (frame >= entry[2]) return 0;
    Ptr store = G(0x012F07E4);
    int bits = I(((Ptr *)P(store, 8))[entry[0]], 0x0C);
    for (int i = 0; i < 7; ++i) if (bits & (1 << i)) return frame > *(unsigned *)(self + 0x30 + i * 4);
    return 1;
}
// ThingTemplate::isEquivalentTo compares names and variation lists; templates do not change during a match, so remember the answers
struct Equivalent { Ptr a, b; int yes; };
static Equivalent s_equivalent[16384];
EXPORT int(__fastcall *o_0013FE10)(Ptr, void *, Ptr) = 0;     // the original, set by speedpatch.py
EXPORT int __fastcall r_0013FE10(Ptr a, void *, Ptr b) {
    if (a == b) return a != 0;
    if (!in_match()) return o_0013FE10(a, 0, b) & 0xFF;
    Equivalent *e = &s_equivalent[(((unsigned)a >> 4) * 31 + ((unsigned)b >> 4)) & 16383];
    if (e->a != a || e->b != b) { e->yes = o_0013FE10(a, 0, b) & 0xFF; e->a = a; e->b = b; }
    return e->yes;
}
// Team::countObjectsByThingTemplate
EXPORT void __fastcall r_000F2670(Ptr team, void *, int count, Ptr *things, int ignoreDead, int *counts, int ignoreUnfinished) {
    for (Ptr o = P(team, 0x0C); o; o = P(o, 0x68 + I(P(o, 0x68), 0) - 100 + 0x260)) {
        Ptr t = P(o, 4);
        if (t && P(t, 4)) t = ((Ptr(__fastcall *)(Ptr))CODE(0x00087A80))(P(t, 4));       // getFinalOverride
        for (int i = 0; i < count; ++i) {
            if (!r_0013FE10(t, 0, things[i])) continue;
            if ((ignoreDead & 0xFF) && (o[0x344] & 1)) continue;
            if ((ignoreUnfinished & 0xFF) && (o[0x90] & 4)) continue;
            ++counts[i];
            break;
        }
    }
}
// ControlBar::findNonConstCommandSet walks the list of all command sets and compares names; remember where each name was found
struct FoundLevel { char text[60]; Ptr level; };
static FoundLevel s_levels[512];
// ExperienceLevelSystem::findLevel goes through all levels of the game and compares names; the definitions do not change in a match
EXPORT Ptr(__fastcall *o_0037FF80)(Ptr, void *, Ptr *) = 0;
EXPORT Ptr __fastcall r_0037FF80(Ptr system, void *, Ptr *name) {
    if (!in_match() || !*name || *(unsigned short *)(*name + 4) >= 60) return o_0037FF80(system, 0, name);
    unsigned h = 0, n = *(unsigned short *)(*name + 4), i;
    for (i = 0; i < n; ++i) h = h * 31 + (*name)[8 + i];
    FoundLevel *f = &s_levels[h & 511];
    for (i = 0; i < n && f->text[i] == (char)(*name)[8 + i]; ++i) {}
    if (f->level && i == n && f->text[n] == 0) return f->level;
    Ptr level = o_0037FF80(system, 0, name);
    for (i = 0; i < n; ++i) f->text[i] = (char)(*name)[8 + i];
    f->text[n] = 0; f->level = level;
    return level;
}
struct FoundSet { Ptr head, set; };
static FoundSet s_sets[1024];
static int same_name(Ptr a, Ptr b) {
    if (a == b) return 1;
    if (!a || !b || *(unsigned short *)(a + 4) != *(unsigned short *)(b + 4)) return 0;
    for (int n = *(unsigned short *)(a + 4), i = 0; i < n; ++i) if (a[8 + i] != b[8 + i]) return 0;
    return 1;
}
EXPORT Ptr(__fastcall *o_004A0270)(Ptr, void *, Ptr *) = 0;
EXPORT Ptr __fastcall r_004A0270(Ptr bar, void *, Ptr *name) {
    if (!in_match() || !*name) return o_004A0270(bar, 0, name);
    unsigned h = *(unsigned short *)(*name + 4);
    for (unsigned i = 0, n = h; i < n; ++i) h = h * 31 + (*name)[8 + i];
    FoundSet *f = &s_sets[h & 1023];
    if (f->set && f->head == P(bar, 0x2C) && same_name(P(f->set, 0x0C), *name)) return f->set;
    Ptr set = o_004A0270(bar, 0, name);
    if (set) { f->head = P(bar, 0x2C); f->set = set; }
    return set;
}

// Object::findModule asks every module of the object for its name key through two jumps; remember the position per object and key.
// A hit is checked against the object's module list, which only ever grows at its end.
struct FoundModule { Ptr *list; int key, id, at; };            // at >= 0: position; < 0: absent, the list had ~at entries
static FoundModule s_modules[4096];
EXPORT Ptr __fastcall r_001BEE60(Ptr object, void *, int key) {
    Ptr *list = (Ptr *)P(object, 0x1F0);
    int id = I(object, 0x74);
    FoundModule *f = &s_modules[(id * 61 + key) & 4095];
    if (f->list == list && f->key == key && f->id == id) {
        if (f->at >= 0) return list[f->at];
        if (list[~f->at] == 0) return 0;
    }
    int i = 0;
    for (; list[i]; ++i) if ((*(int(__fastcall **)(Ptr))(P(list[i], 0) + 0x10))(list[i]) == key) break;
    f->list = list; f->key = key; f->id = id; f->at = list[i] ? i : ~i;
    return list[i];
}
// PathfindCellInfo::putOnSortedList: the original goes from record to cell and back to the same record at every step
EXPORT void __fastcall r_003F6B70(Ptr self, void *, Ptr *head) {
    Ptr *slot = head, cur = *head;
    unsigned short cost = *(unsigned short *)(self + 0x10);
    while (cur && P(cur, 0x28) && *(unsigned short *)(cur + 0x10) <= cost) { slot = (Ptr *)(cur + 0x2C); cur = *slot; }
    if (P(self, 0x30)) {
        *(Ptr *)P(self, 0x30) = P(self, 0x2C);
        if (P(self, 0x2C)) P(P(self, 0x2C), 0x30) = P(self, 0x30);
        P(self, 0x30) = 0; P(self, 0x2C) = 0;
    }
    P(self, 0x30) = (Ptr)slot;
    Ptr first = *slot;
    P(self, 0x2C) = first;
    if (first) P(first, 0x30) = self + 0x2C;
    *slot = self;
}
// The three shroud circle rows (look, unlook, count) call a function per map cell and player; the usual cell only counts up or down
static int cell_row(Ptr manager, int x1, int x2, int y, Ptr *first, Ptr *last) {        // PartitionManager::getCellRange
    int width = I(manager, 0x24);
    if (x2 < 0 || x1 >= width || y < 0 || y >= I(manager, 0x28)) return 0;
    Ptr row = P(manager, 0x2C) + width * y * 0x68;
    *first = x1 > 0 ? row + x1 * 0x68 : row;
    *last = row + (x2 < width ? x2 + 1 : width) * 0x68;
    return 1;
}
typedef void(__fastcall *CellChange)(Ptr cell, void *, Ptr manager, int player);
EXPORT int __fastcall r_008F96B0(Ptr self, void *, int x1, int x2, int y) {
    Ptr first, last;
    if (!cell_row(P(self, 0), x1, x2, y, &first, &last)) return 1;
    int player = 0;
    for (unsigned mask = I(self, 4); mask; mask >>= 1, ++player) {
        if (!(mask & 1)) continue;
        for (Ptr c = first; c != last; c += 0x68) {
            unsigned short *n = (unsigned short *)(c + 4 + player * 6);
            if ((unsigned short)(*n - 1) < 0xFFFD) ++*n;             // 1..0xFFFD: seen before and after
            else ((CellChange)CODE(0x008FC300))(c, 0, P(self, 0), player);
        }
    }
    return 1;
}
EXPORT int __fastcall r_008F9720(Ptr self, void *, int x1, int x2, int y) {
    Ptr first, last;
    if (!cell_row(P(self, 0), x1, x2, y, &first, &last)) return 1;
    int player = 0;
    for (unsigned mask = I(self, 4); mask; mask >>= 1, ++player) {
        if (!(mask & 1)) continue;
        for (Ptr c = first; c != last; c += 0x68) {
            unsigned short *n = (unsigned short *)(c + 4 + player * 6);
            if ((unsigned short)(*n - 2) < 0xFFFD) --*n;             // 2..0xFFFE: seen before and after
            else ((CellChange)CODE(0x008FC3B0))(c, 0, P(self, 0), player);
        }
    }
    return 1;
}
EXPORT int __fastcall r_008F9790(Ptr self, void *, int x1, int x2, int y) {
    Ptr first, last;
    if (!cell_row(P(self, 0), x1, x2, y, &first, &last)) return 1;
    int player = 0, counter = I(self, 8), amount = I(self, 0x0C);
    for (unsigned mask = I(self, 4); mask; mask >>= 1, ++player) {
        if (!(mask & 1)) continue;
        for (Ptr c = first; c != last; c += 0x68) {
            unsigned short *n = (unsigned short *)(c + 6 + player * 6 + counter * 2);
            int v = *n + amount;
            *n = (unsigned short)(v < 0 ? 0 : v > 0xFFFF ? 0xFFFF : v);
        }
    }
    return 1;
}
// AttributeModifierPoolUpdate::getAttributeModifierMultiplier and ...Bonus. volatile: the sum is rounded to float at every step, as in the original
static Ptr active_value(Ptr self, unsigned frame, unsigned *entry, unsigned attribute) {
    if (!r_00368B80(self, 0, frame, entry)) return 0;
    Ptr definition = ((Ptr *)P(G(0x012F07E4), 8))[entry[0]];     // isModifierActive has just read this one
    for (Ptr v = P(definition, 0); v != P(definition, 4); v += 8) if (*(unsigned *)v == attribute) return v + 4;
    return 0;
}
EXPORT int __fastcall r_00368C50(Ptr self, void *, unsigned attribute, volatile float *out) {
    int found = 0;
    *out = 1.0f;
    if (TheGameLogic == 0) return 0;
    unsigned frame = I(TheGameLogic, 0x3C);
    for (unsigned *e = (unsigned *)P(self, 0x20); e != (unsigned *)P(self, 0x24); e += 4) {
        Ptr v = active_value(self, frame, e, attribute);
        if (v) { found = 1; *out = *(float *)v * *out; }
    }
    return found;
}
EXPORT int __fastcall r_00369460(Ptr self, void *, unsigned attribute, volatile float *out) {
    int found = 0;
    *out = 0.0f;
    if (TheGameLogic == 0) return 0;
    unsigned frame = I(TheGameLogic, 0x3C);
    for (unsigned *e = (unsigned *)P(self, 0x20); e != (unsigned *)P(self, 0x24); e += 4) {
        Ptr v = active_value(self, frame, e, attribute);
        if (v) { found = 1; *out = *(float *)v + *out; }
    }
    return found;
}
// GameLogic::update reads the wake-up frame of every update module of the match, thousands of scattered cache lines per frame:
// fetch the one ten entries ahead. Entered in place of the three instructions that load the current entry.
static const unsigned s_afterLoad = CODE(0x0038DF80);
EXPORT __declspec(naked) void r_0038DF79() {
    __asm {
        mov edx, [esi]
        lea edi, [edx + eax * 4 + 40]
        cmp edi, [esi + 4]
        jae near_end
        mov edi, [edi]
        prefetcht0 [edi + 0x14]
    near_end:
        mov edi, [edx + eax * 4]
        test edi, edi
        jmp dword ptr [s_afterLoad]
    }
}
// STLport's tree iterator step, compiled without optimisation in the game
struct Node { int colour; Node *parent, *left, *right; };
EXPORT Node *__cdecl r_0082B870(Node *n) {
    if (n->right) {
        for (n = n->right; n->left;) n = n->left;
        return n;
    }
    Node *up = n->parent;
    while (n == up->right) { n = up; up = up->parent; }
    return n->right != up ? up : n;
}
// map<pair<string, string>, ScriptCounter>::insert: every read of a script counter compares its way down the tree of all counters.
// Counters are never erased during a match; remember the node of each name pair.
struct Inserted { Ptr node; unsigned char added; };
struct FoundCounter { Ptr tree, node; };
static FoundCounter s_counters[4096];
static unsigned mix(unsigned h, Ptr s) {
    if (s) for (unsigned i = 0, n = *(unsigned short *)(s + 4); i < n; ++i) h = h * 31 + s[8 + i];
    return h * 31;
}
EXPORT Inserted *(__fastcall *o_00341C70)(Ptr, void *, Inserted *, Ptr *) = 0;
EXPORT Inserted *__fastcall r_00341C70(Ptr tree, void *, Inserted *out, Ptr *pair) {
    if (!in_match()) return o_00341C70(tree, 0, out, pair);
    FoundCounter *f = &s_counters[mix(mix(0, pair[0]), pair[1]) & 4095];
    if (f->tree == tree && same_name(P(f->node, 0x10), pair[0]) && same_name(P(f->node, 0x14), pair[1])) {
        out->node = f->node; out->added = 0;
        return out;
    }
    o_00341C70(tree, 0, out, pair);
    f->tree = tree; f->node = out->node;
    return out;
}
// Team::getRelationship and Player::getRelationship (friend, foe or neutral): hash lookups by team, then by player, called for every pair of units
// that see each other. table: +8 first bucket, +0xC end, +0x14 entries; node: next, key, answer
static __forceinline Ptr find_relation(Ptr table, unsigned key) {
    if (I(table, 0x14) == 0) return 0;
    Ptr *bucket = (Ptr *)P(table, 0x08);
    unsigned size = (unsigned)((Ptr *)P(table, 0x0C) - bucket);
    Ptr n = bucket[key < size ? key : key % size];
    while (n && *(unsigned *)(n + 4) != key) n = P(n, 0);
    return n;
}
EXPORT int __fastcall r_000D19C0(Ptr player, void *, Ptr team) {
    if (!team) return 1;
    Ptr n = find_relation(P(player, 0x290), I(team, 8));
    if (n) return I(n, 8);
    Ptr owner = P(team, 4) ? P(P(team, 4), 8) : 0;
    n = owner ? find_relation(P(player, 0x28C), I(owner, 0x24)) : 0;
    return n ? I(n, 8) : 1;
}
EXPORT int __fastcall r_000F0E00(Ptr self, void *, Ptr team) {
    if (team) {
        Ptr n = find_relation(P(self, 0xEC), I(team, 8));
        if (n) return I(n, 8);
        Ptr owner = P(team, 4) ? P(P(team, 4), 8) : 0;
        n = owner ? find_relation(P(self, 0xF0), I(owner, 0x24)) : 0;
        if (n) return I(n, 8);
    }
    Ptr prototype = P(self, 4);
    return r_000D19C0(prototype ? P(prototype, 8) : 0, 0, team);
}

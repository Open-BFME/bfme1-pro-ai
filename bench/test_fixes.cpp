// g++ -m32 -std=c++17 -w bench/test_fixes.cpp -o build/test_fixes && build/test_fixes
// native/fixes.cpp in a made-up world of objects, containers and teams with the game's layouts. 32 bits, as the game.
#include <cassert>
#include <cstdio>
#include <cstring>
#include <vector>
#define __declspec(x)
#define __cdecl
#define __fastcall __attribute__((fastcall))
#define PTR(p, o) (*(Ptr *)((Ptr)(p) + (o)))
#define I(p, o) (*(int *)((Ptr)(p) + (o)))
#define VIRTUAL(ret, args, object, slot) (*(ret(__fastcall **) args)(PTR(object, 0) + (slot)))
static unsigned char *TheGameLogic;
#include "../native/fixes.cpp"
using fixes::Ptr;

static Ptr zeroed(int size) { Ptr p = new unsigned char[size]; std::memset(p, 0, size); return p; }
static Ptr struck_off, let_go;                               // whom a battalion / another container has dismissed
static Ptr __fastcall is_battalion(void *contain) { return PTR(contain, 0x18); }
static void __fastcall strike_off(void *, void *, Ptr man) { struck_off = man; PTR(man, 0x214) = 0; }
static void __fastcall dismiss(void *, void *, Ptr man, int) { let_go = man; PTR(man, 0x214) = 0; }
static Ptr container(int battalion, int garrison = 0) {      // an object with a contain module
    Ptr o = zeroed(0x400), contain = zeroed(0x100), table = zeroed(0x200), horde = zeroed(0x100), horde_table = zeroed(0x200);
    PTR(o, 0x1FC) = contain; PTR(contain, 0) = table; PTR(contain, 0x18) = battalion ? horde : 0; PTR(horde, 0) = horde_table;
    PTR(table, 0x68) = (Ptr)is_battalion; PTR(table, 0x90) = (Ptr)dismiss; PTR(horde_table, 0x38) = (Ptr)strike_off; I(table, 0x40) = garrison ? 0x00410E42 : 0x00446E20;
    return o;
}
int main() {
    using namespace fixes;
    Ptr man = zeroed(0x400), battalion = container(1), tower = container(0, 1);
    fix_taken_twice(man);                                    // nobody else has him: nothing happens
    assert(!struck_off && !let_go);
    PTR(man, 0x214) = battalion; fix_taken_twice(man);
    assert(struck_off == man && !let_go && !PTR(man, 0x214));
    PTR(man, 0x214) = tower; fix_taken_twice(man);
    assert(let_go == man && !PTR(man, 0x214));

    assert(!fix_take_deleted(0) && !fix_take_deleted(man));
    I(man, 0x90) = 8; assert(!fix_take_deleted(man));
    I(man, 0x90) = 9; assert(fix_take_deleted(man));

    Ptr mine = zeroed(0x400), other = zeroed(0x400), face = zeroed(0x100) + 0xDC;
    PTR(face, -0xDC) = mine;
    assert(fix_combine_deleted(5, face, other) == 5);
    I(other, 0x90) = 1; assert(fix_combine_deleted(5, face, other) == (5 | 0x04000000));
    I(other, 0x90) = 0; I(mine, 0x90) = 1; assert(fix_combine_deleted(0, face, other) == 0x04000000);

    assert(fix_guard_nobody(0) && !fix_guard_nobody(man));

    Ptr player = zeroed(0x400), prototype = zeroed(0x100), team = zeroed(0x100), standing = zeroed(0x100), camp = container(0, 1), beast = container(0);
    PTR(team, 4) = prototype; PTR(prototype, 8) = player; PTR(player, 0x230) = standing;
    PTR(PTR(tower, 0x1FC), 0xB4) = team; PTR(PTR(camp, 0x1FC), 0xB4) = standing; PTR(PTR(beast, 0x1FC), 0xB4) = team;       // the last: something else lies there in other containers
    TheGameLogic = zeroed(0x200); PTR(TheGameLogic, 0xA8) = man; PTR(man, 0x88) = tower; PTR(tower, 0x88) = camp; PTR(camp, 0x88) = beast;
    fix_forget_team(team);
    assert(PTR(PTR(tower, 0x1FC), 0xB4) == standing && PTR(PTR(camp, 0x1FC), 0xB4) == standing && PTR(PTR(beast, 0x1FC), 0xB4) == team);
    PTR(standing, 4) = prototype; fix_forget_team(standing);  // the standing team itself goes, at the end of a match
    assert(!PTR(PTR(tower, 0x1FC), 0xB4) && !PTR(PTR(camp, 0x1FC), 0xB4));
    std::puts("fixes: all well");
}

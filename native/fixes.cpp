// fixes.cpp: faults of the game itself that end in a crash, repaired where they arise, whoever causes them: a player, EA's AI or ours.
// Each does something only in the case that used to lead to the crash; everything else runs the game's own instructions as before.
// They run in the game's logic, the same on every machine. bench/test_fixes.cpp tests them, native/README.md says how to check a game.
namespace fixes {
typedef unsigned char *Ptr;
enum { STATUS = 0x90, DESTROYED = 1, CONTAIN = 0x1FC, HELD_BY = 0x214 };

// OpenContain::addToContain, just before the man gets his new holder. He was free when the function began, but it has fired the beast's grab
// weapon since: that can kill the farm he came from, and a dying farm closes its unfinished battalion, which takes him in. The battalion would
// keep him on its list and never hear of his death. It lets him go, by the same call as when a beast grabs a man out of a finished battalion.
extern "C" __declspec(dllexport) void __cdecl fix_taken_twice(Ptr man) {
    Ptr holder = PTR(man, HELD_BY);
    if (holder == 0) return;
    Ptr contain = PTR(holder, CONTAIN), battalion = VIRTUAL(Ptr, (void *), contain, 0x68)(contain);
    if (battalion) VIRTUAL(void, (void *, void *, Ptr), battalion, 0x38)(battalion, 0, man);
    else VIRTUAL(void, (void *, void *, Ptr, int), contain, 0x90)(contain, 0, man, 0);
}

// The same function at its start. An object on the list of the deleted has already said goodbye to its holder and will not do so again:
// whoever takes it in now lists it for ever. The game itself refuses a man whom somebody holds; it forgot this one.
extern "C" __declspec(dllexport) int __cdecl fix_take_deleted(Ptr man) { return man && I(man, STATUS) & DESTROYED; }

// HordeContain::canCombine. A battalion that has been merged or has changed formation stays in its team, without men, until the end of the
// frame; so a merge from a script on the team, or the second of two orders that arrive together, finds it. It still names its former banner
// carrier. The next instruction refuses a battalion with this bit in its status.
extern "C" __declspec(dllexport) int __cdecl fix_combine_deleted(int status, Ptr battalion, Ptr other) {
    enum { REFUSED = 0x04000000 };
    return (I(PTR(battalion, -0xDC), STATUS) | I(other, STATUS)) & DESTROYED ? status | REFUSED : status;
}

// AIUpdateInterface::privateGuardObject. An order to a busy unit is stored with the target's number and looked up again when the unit is
// free. A target that has gone by then is 0. EA's own scripts have teams guard a barracks. The order lapses, and the unit stays free.
extern "C" __declspec(dllexport) int __cdecl fix_guard_nobody(Ptr target) { return target == 0; }

// TeamFactory::teamAboutToBeDeleted. While somebody is in a building it belongs to his player, and the building remembers its own team by
// address. An empty script team is deleted, also when a garrisoned building is its last member. The building then goes back to its owner's
// standing team, not to an address where nothing, or another player's team, is.
extern "C" __declspec(dllexport) void __cdecl fix_forget_team(Ptr team) {
    enum { RECALC = 0x40, GARRISON_RECALC = 0x00410E42 /* only garrisons have this function there */, OWN_TEAM = 0xB4, STANDING_TEAM = 0x230 };
    Ptr prototype = PTR(team, 4), player = prototype ? PTR(prototype, 8) : 0, instead = player ? PTR(player, STANDING_TEAM) : 0;
    for (Ptr o = PTR(TheGameLogic, 0xA8); o; o = PTR(o, 0x88)) {
        Ptr contain = PTR(o, CONTAIN);
        if (contain && I(PTR(contain, 0), RECALC) == GARRISON_RECALC && PTR(contain, OWN_TEAM) == team) PTR(contain, OWN_TEAM) = instead == team ? 0 : instead;
    }
}
}

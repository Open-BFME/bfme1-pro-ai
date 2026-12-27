#include <cassert>

static int s_me = 4, s_frame, records, writes, value, yes;
static int s_log = 1;
static const char *env;
static const char *c_getenv(const char *) { return env; }
static void fatal(const char *error) { throw error; }
static int c_fprintf(int, const char *, int f, int player, int x, int decision) {
    assert(f == s_frame && player == 4);
    value = x; yes = decision; ++records;
    return 1;
}
static int c_fflush(int) { ++writes; return 0; }
#include "threshold.h"

int main() {
    Threshold gate;
    gate.configure(6);
    s_frame = 6;
    gate.finish_turn();
    assert(value == -1 && yes == -1);
    s_frame = 11;
    assert(!gate.at_least(5));
    gate.finish_turn();
    assert(value == 5 && yes == 0 && writes == 2 && records == 2);
    try { gate.at_least(8); assert(false); } catch (const char *) {}
    s_frame = 16;
    assert(gate.at_least(6));
    assert(writes == 3 && records == 3);
    env = "threshold=0";
    gate.configure(6);
    assert(gate.at_least(0));
    const char *bad[] = {"", "X=2", "threshold=", "threshold=-1", "threshold=02", "threshold=2,threshold=2"};
    for (unsigned i = 0; i < sizeof(bad)/sizeof(*bad); ++i) {
        env = bad[i];
        try { gate.configure(6); assert(false); } catch (const char *) {}
    }
}

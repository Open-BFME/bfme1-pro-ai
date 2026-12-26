// What a human ally wants with his beacon. The scripts tell of a new one and answer him with a beacon of their own; an attack is
// carried to its end here, whatever the scripts' clock says. The state is in script counters, because army and siege
// engines follow the same wish and the scripts read nx_WishSay: 1 "we gather, too few yet", 2 "we come".
enum { NO_WISH, WISH_HOLD, WISH_GATHER, WISH_ATTACK };
static int attack_wished(float *x, float *y) {
    if (counter("nx_Wish") != WISH_ATTACK) return 0;
    *x = (float)counter("nx_WishX"); *y = (float)counter("nx_WishY");
    return 1;
}

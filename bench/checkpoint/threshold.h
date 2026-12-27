// Test builds only. Include in brain.cpp before the behaviours. The knob must
// be private to this predicate: that is what makes equal answers sufficient.
class Threshold {
    int limit, last;
    void record(int value, int yes) {
        if (!s_log || s_frame <= last) fatal("threshold: missing log or duplicate decision");
        last = s_frame;
        if (c_fprintf(s_log, "{\"ev\":\"gate\",\"f\":%d,\"player\":%d,\"value\":%d,\"yes\":%d}\n",
                      s_frame, s_me, value, yes) < 0 || c_fflush(s_log)) fatal("threshold: log write failed");
    }
public:
    void configure(int original) {
        const char *p = c_getenv("BFME_TUNE");
        limit = original;
        last = -1;
        if (!p) return;
        for (const char *key = "threshold="; *key; ++key)
            if (*p++ != *key) fatal("expected BFME_TUNE=threshold=N (0..9)");
        if (*p < '0' || *p > '9' || p[1]) fatal("expected one threshold digit");
        limit = *p - '0';
    }
    int at_least(int value) {
        if (value < 0) fatal("threshold: negative count");
        int yes = value >= limit;
        record(value, yes);
        return yes;
    }
    void finish_turn() {
        // A missing probe must not look like an unreachable branch.
        if (last != s_frame) record(-1, -1);
    }
};

// No CRT in the payload. A single ordered pass also rejects repeats and noncanonical strings.
struct TuneSetting { const char *name; int low, baseline, high, *value; };
#include "settings.inc"

static int parse_tune(const char *s) {
    int i;
    for (i = 0; i < sizeof(s_tune) / sizeof(s_tune[0]); ++i) *s_tune[i].value = s_tune[i].baseline;
    if (!s) return 1;
    for (i = 0; i < sizeof(s_tune) / sizeof(s_tune[0]); ++i) {
        const TuneSetting &k = s_tune[i];
        int j = 0;
        while (k.name[j] && k.name[j] == s[j]) ++j;
        if (k.name[j] || s[j] != '=') continue;
        s += j + 1;
        if (*s < '0' || *s > '9' || (*s == '0' && s[1] >= '0' && s[1] <= '9')) return 0;
        int n = 0;
        do {
            n = n * 10 + *s++ - '0';
            if (n > k.high) return 0;  // high <= 9999; reject before overflow
        } while (*s >= '0' && *s <= '9');
        if (n < k.low || n == k.baseline) return 0;
        *k.value = n;
        if (!*s) return 1;
        if (*s++ != ',') return 0;
    }
    return 0;
}

static void configure_tune() {
    const char *s = c_getenv("BFME_TUNE");
    if (!parse_tune(s)) fatal("invalid BFME_TUNE: expected sorted non-default name=integer pairs within bounds");
    if (s && s_log) { c_fprintf(s_log, "{\"ev\":\"tune\",\"params\":\"%s\"}\n", s); c_fflush(s_log); }
}

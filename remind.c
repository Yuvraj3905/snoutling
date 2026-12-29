// Reminders: understanding "Call mom at 5 pm", and the file that keeps them. Included by rottie.c.
typedef struct { long long id, when, base; int every; char text[160]; } Rem;  // seconds since 1970; every: minutes, 0 = once; base: what it was set for, while 'when' may be put off
enum { MAXREM = 100, SNOOZE = 600 };
#define HINT "Say when: in 20 min, at 5:30 pm, Friday at 9, every day at 8"
static Rem rems[MAXREM + 1]; static int nrem;

static int same(const char *a, const char *list) {  // is the word one of these, separated by spaces?
    size_t n = strlen(a);
    for (const char *p = list; *p; p += *p == ' ') { size_t l = strcspn(p, " "); if (l == n && !strncasecmp(p, a, n)) return 1; p += l; }
    return 0;
}
static int unit(const char *s) { return same(s, "m min mins minute minutes") ? 1 : same(s, "h hr hrs hour hours") ? 60 : same(s, "d day days") ? 1440 : same(s, "w week weeks") ? 10080 : 0; }
static int span_words(char **w, int n, int *minutes) {  // "20 min", "2h", "an hour", "half an hour", "hour": how many words
    if (n > 2 && same(w[0], "half") && same(w[1], "an") && same(w[2], "hour")) return *minutes = 30, 3;
    if (n > 1 && same(w[0], "a an one") && unit(w[1])) return *minutes = unit(w[1]), 2;
    if (!n) return 0;
    size_t k = strspn(w[0], "0123456789"); if (!k) return (*minutes = unit(w[0])) ? 1 : 0;
    if (k > 5) return 0;
    int glued = w[0][k] != 0, u = glued ? unit(w[0] + k) : n > 1 ? unit(w[1]) : 0; long v = atol(w[0]) * u;
    return v >= 1 && v <= 366 * 1440 ? *minutes = v, 2 - glued : 0;
}
static int clock_words(char **w, int n, int *h, int *m, int *loose) {  // "17:00", "5:30 pm", "5pm", "5", "noon". loose: morning or evening was not said
    *m = *loose = 0; if (!n) return 0;
    if (same(w[0], "noon midnight")) return *h = same(w[0], "noon") ? 12 : 0, 1;
    size_t k = strspn(w[0], "0123456789"); const char *r = w[0] + k; int used = 1; if (k < 1 || k > 2) return 0;
    *h = atoi(w[0]);
    if (*r == ':') { if (strspn(r + 1, "0123456789") != 2) return 0; *m = atoi(r + 1); r += 3; }
    if (!*r && n > 1 && same(w[1], "am pm a.m. p.m.")) r = w[1], used = 2;
    if (*r) { if (!same(r, "am pm a.m. p.m.") || *h < 1 || *h > 12) return 0; *h = *h % 12 + (*r == 'p' || *r == 'P' ? 12 : 0); }
    else *loose = *h >= 1 && *h <= 12 && w[0][0] != '0';
    return *h < 24 && *m < 60 ? used : 0;
}
static long long on_day(long long now, int days, int h, int m) { time_t t = now; struct tm d = *localtime(&t); d.tm_mday += days; d.tm_hour = h; d.tm_min = m; d.tm_sec = 0; d.tm_isdst = -1; return mktime(&d); }
static long long step(long long t, int every) {  // whole days keep the time of day when the clocks change
    time_t c = t; struct tm d = *localtime(&c); return every % 1440 ? t + every * 60LL : on_day(t, every / 1440, d.tm_hour, d.tm_min);
}
static int one_of(const char *s, const char *const *names, int n) {  // which name this is, whole or its first three letters, or -1
    size_t l = strlen(s); for (int i = 0; i < n; i++) if (!strcasecmp(s, names[i]) || (l == 3 && !strncasecmp(s, names[i], 3))) return i;
    return -1;
}
static const char *const weekdays[] = {"Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"}, *const months[] = {"January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"};
static int day_number(const char *s) { size_t k = strspn(s, "0123456789"); int v = atoi(s); return k >= 1 && k <= 2 && v >= 1 && v <= 31 && (!s[k] || same(s + k, "st nd rd th")) ? v : 0; }
static int weekday(const char *s, int *plural) {
    char b[12]; size_t l = strlen(s); *plural = l > 6 && l < sizeof b && (s[l - 1] == 's' || s[l - 1] == 'S'); if (!*plural) return one_of(s, weekdays, 7);
    memcpy(b, s, l); b[l - 1] = 0; int w = one_of(b, weekdays, 7); return w;
}
static int year(const char *s) { return strlen(s) == 4 && strspn(s, "0123456789") == 4 && *s == '2' ? atoi(s) : 0; }
static int day_words(char **w, int n, long long now, int skip, int *days, int *every) {  // "Monday", "on Fri", "every Tuesday", "Jan 5", "5th January". skip: not today
    if (!n) return 0;
    int rep = same(w[0], "every"), said = rep || same(w[0], "on next this"), k = said, many; if (said && k < n && same(w[k], "next this")) k++;
    if (k >= n) return 0;
    time_t t = now; struct tm d = *localtime(&t); int wd = weekday(w[k], &many);
    if (wd >= 0 && (said || strlen(w[k]) > 3)) { *days = (wd - d.tm_wday + 7) % 7; if (!*days && (skip || same(w[k ? k - 1 : 0], "next"))) *days = 7; *every = rep || many ? 10080 : 0; return k + 1; }  // "sat" or "sun" alone may be other words
    if (rep || k + 1 >= n) return 0;
    int first = one_of(w[k], months, 12), mon = first >= 0 ? first : one_of(w[k + 1], months, 12), num = day_number(w[k + (first >= 0)]); if (mon < 0 || !num) return 0;
    int only = k + 2 < n ? year(w[k + 2]) : 0;
    for (int y = 0; y < 9; y++) {  // the next one; February 29 may be years away
        struct tm e = {.tm_year = d.tm_year + y, .tm_mon = mon, .tm_mday = num, .tm_hour = 12, .tm_isdst = -1}; time_t at = mktime(&e); if (e.tm_mon != mon || (only && e.tm_year != only - 1900)) continue;
        *days = lround((at - on_day(now, 0, 12, 0)) / 86400.0); if (*days > 0 || (!*days && !skip)) { *every = 0; return k + 2 + !!only; }
    }
    return 0;
}
static int dated_words(char **w, int n, long long now, Rem *r) {  // a weekday or date with or without a time, before or after it
    for (int skip = 0; skip < 2; skip++) {
        int days, every, h = 9, m = 0, loose = 0, k = day_words(w, n, now, skip, &days, &every), c, at;
        if (k) { at = k < n && same(w[k], "at"); c = clock_words(w + k + at, n - k - at, &h, &m, &loose); if (c) k += at + c; else if (at) return 0; else h = 9, m = loose = 0; }
        else { if (n < 2 || !same(w[0], "at") || !(c = clock_words(w + 1, n - 1, &h, &m, &loose)) || !(k = day_words(w + 1 + c, n - 1 - c, now, skip, &days, &every))) return 0; k += 1 + c; }
        if (loose && h < 7) h += 12;
        r->every = every; if ((r->when = on_day(now, days, h, m)) > now) return k;
    }
    return 0;
}
static int when_words(char **w, int n, long long now, Rem *r) {  // how many words tell the time, 0 if they do not
    int k = 0, h = 9, m = 0, loose = 0, c, v; r->every = 0; if (!n) return 0;
    if ((k = dated_words(w, n, now, r))) return k;
    if (same(w[0], "in after") && (k = span_words(w + 1, n - 1, &v))) return r->when = v >= 1440 ? step(now, v) : now + v * 60LL, k + 1;
    int daily = same(w[0], "daily") ? 1 : same(w[0], "every") && (k = span_words(w + 1, n - 1, &v)) ? k + 1 : 0; if (same(w[0], "daily")) v = 1440;
    if (daily && v % 1440) return r->every = v, r->when = now + v * 60LL, daily;
    int day = !daily && same(w[0], "today tomorrow"), next = day && same(w[0], "tomorrow"), at; k = daily ? daily : day;
    at = k < n && same(w[k], "at"); c = clock_words(w + k + at, n - k - at, &h, &m, &loose);
    if (!c) { if (at || !(daily || next)) return 0; h = 9; m = loose = 0; } else if (!at && !k) return 0;  // a number alone is not a time
    k += c ? at + c : 0;
    if (!daily && !day) {  // "at 5 tomorrow", "at 5 every day"
        if (k < n && same(w[k], "today tomorrow")) next = same(w[k], "tomorrow"), day = 1, k++;
        else if (k < n && same(w[k], "daily")) daily = 1, v = 1440, k++;
        else if (k + 1 < n && same(w[k], "every") && (c = span_words(w + k + 1, n - k - 1, &v)) && v % 1440 == 0) daily = 1, k += c + 1;
    }
    if (daily) r->every = v;
    if (loose && !daily && !next) {  // the next time a clock shows it, but nobody means the night
        for (int i = 0; i < 4; i++) if (h % 12 + 12 * (i % 2) >= 7 && (r->when = on_day(now, i / 2, h % 12 + 12 * (i % 2), m)) > now) break;
        return day && r->when >= on_day(now, 1, 0, 0) ? 0 : k;
    }
    if (loose && h < 7) h += 12;
    r->when = on_day(now, next, h, m); if (r->when <= now) { if (day) return 0; r->when = on_day(now, 1, h, m); }
    return k;
}
static int weekday_in(char **w, int n) { int many; for (int i = 0; i < n; i++) if (weekday(w[i], &many) >= 0) return 1; return 0; }
static const char *parse_reminder(const char *line, long long now, Rem *r) {  // 0, or what is wrong
    char b[160], bare[160], *w[80], *text[80]; int n = 0, from = 0, to, k; memset(r, 0, sizeof *r); if (strlen(line) >= sizeof b) return "That is too long";
    strcpy(b, line); for (char *c = b; *c; c++) if ((unsigned char)*c < ' ' || *c == 127) *c = ' ';
    for (char *t = strtok(b, " "); t && n < 80; t = strtok(0, " ")) text[n++] = t;
    memcpy(bare, b, sizeof b); for (int i = 0; i < n; i++) { w[i] = bare + (text[i] - b); size_t l = strlen(w[i]); if (l > 1 && w[i][l - 1] == ',') w[i][l - 1] = 0; }  // "Jan 5, at 3 pm"
    if (n > 2 && same(w[0], "remind") && same(w[1], "me")) from = 2;
    if (from && n > 3 && same(w[2], "to")) from = 3;
    to = n; if (from == n) return HINT;
    for (int i = from + 1; i < n; i++) if (when_words(w + i, n - i, now, r) == n - i) { to = i; break; }
    if (to < n && same(w[to - 1], "today")) return "That time has already passed today";
    if (to < n && to - from == 1 && same(w[from], "on next this at in every")) return HINT;  // no word about what
    int several = to < n && to - from > 1 && same(w[to - 1], "and or"), y = to < n && to - from > 3 && year(w[to - 1]), e = to - y;
    if (to < n && to - from > 1 && weekday(w[to - 1 - several], &k) >= 0 && strlen(w[to - 1 - several]) > 3 && weekday_in(w + to, n - to)) return "One day at a time: add one reminder for each day";
    if (to < n && (same(w[to - 1], "every each") || (to - from > 1 && same(w[to - 2], "every each") && (weekday(w[to - 1], &k) >= 0 || same(w[to - 1], "other weekday weekend month year morning afternoon evening night"))))) return "It can repeat: every 2 hours, every day, every Monday, every 2 weeks";
    if (to < n && e - from > 2) for (int i = 0; i < 2; i++) if (one_of(w[e - 2 + i], months, 12) >= 0 && strspn(w[e - 1 - i], "0123456789") && strlen(w[e - 1 - i]) < 5) return "That date is over, or does not exist";  // a date it could not use must not become just a time
    if (to == n) { k = when_words(w + from, n - from, now, r); if (!k || from + k >= n) return HINT; from += k; if (n - from > 1 && same(w[from], "to")) from++; }
    for (int i = from; i < to; i++) { if (i > from) strcat(r->text, " "); strcat(r->text, i == to - 1 ? w[i] : text[i]); }
    r->base = r->when; return 0;
}
static void describe(const Rem *r, long long now, char *out, size_t n) {  // "Tomorrow 9:00 AM, every day"
    time_t t = r->when; struct tm d = *localtime(&t); char day[60], rep[40] = ""; int e = r->every;
    if (r->when < on_day(now, 0, 0, 0) || r->when >= on_day(now, 2, 0, 0)) { int l = snprintf(day, sizeof day, "%.3s %.3s %d,", weekdays[d.tm_wday], months[d.tm_mon], d.tm_mday); if (r->when > now + 300 * 86400LL) snprintf(day + l, sizeof day - l, " %d,", d.tm_year + 1900); }
    else strcpy(day, r->when < on_day(now, 1, 0, 0) ? "Today" : "Tomorrow");
    int size = e % 10080 == 0 ? 10080 : e % 1440 == 0 ? 1440 : e % 60 == 0 ? 60 : 1, c = e / size; const char *u = size == 10080 ? "week" : size == 1440 ? "day" : size == 60 ? "hour" : "min";
    if (e && c == 1) snprintf(rep, sizeof rep, ", every %s", *u == 'm' ? "minute" : u); else if (e) snprintf(rep, sizeof rep, ", every %d %s%s", c, u, *u == 'm' ? "" : "s");
    snprintf(out, n, "%s %d:%02d %s%s", day, (d.tm_hour + 11) % 12 + 1, d.tm_min, d.tm_hour < 12 ? "AM" : "PM", rep);
}

// ---- the list. Several pets and the window share one file, so every change reads it, changes it and writes it under a lock.
static Rem *rem_find(long long id) { for (int i = 0; i < nrem; i++) if (id && rems[i].id == id) return &rems[i]; return 0; }
static void rem_drop(Rem *r) { memmove(r, r + 1, (rems + --nrem - r) * sizeof *r); }
static int rem_put(Rem r, long long now) {
    if (nrem >= MAXREM) return 0;
    r.id = now; for (int i = 0; i < nrem; i++) if (rems[i].id >= r.id) r.id = rems[i].id + 1;
    rems[nrem++] = r; return 1;
}
static int rem_claim(long long now, Rem *out) {  // the one due longest. It is put off at once: no other pet takes it, and it comes back if nobody answers
    Rem *b = 0; for (int i = 0; i < nrem; i++) if (rems[i].id && rems[i].when <= now && (!b || rems[i].when < b->when)) b = &rems[i];
    if (!b) return 0;
    *out = *b; b->when = now + SNOOZE; return 1;
}
static int rem_done(long long id, long long now) {
    Rem *r = rem_find(id); if (!r) return 0;
    if (!r->every) { rem_drop(r); return 1; }
    if (r->every % 1440 && r->base <= now) r->base += (now - r->base) / (r->every * 60LL) * r->every * 60LL;  // skips what was missed
    while (r->base <= now) { long long next = step(r->base, r->every); r->base = next > r->base ? next : now + 86400; }
    r->when = r->base; return 1;
}
static int rem_read(FILE *f) {  // one per line: id when base every text. Lines it does not understand are kept as they are. 0: do not write this file back
    char l[512]; nrem = 0;
    while (fgets(l, sizeof l, f)) {
        size_t n = strcspn(l, "\r\n"); if (!l[n] && !feof(f)) return 0;
        l[n] = 0; if (!n) continue;
        if (nrem == MAXREM + 1) return 0;
        Rem r = {0}; int at = 0; size_t tl;
        if (sscanf(l, "%lld %lld %lld %d %n", &r.id, &r.when, &r.base, &r.every, &at) < 4 || !at || r.id < 1 || r.when < 0 || r.base < 0 || r.when > 1LL << 40 || r.base > 1LL << 40 || r.every < 0 || r.every > 366 * 1440 || !(tl = strlen(l + at)) || tl >= sizeof r.text)
            { if (n >= sizeof r.text) return 0; r = (Rem){0}; at = 0; }
        strcpy(r.text, l + at); rems[nrem++] = r;
    }
    return !ferror(f);
}
static int rem_write(FILE *f) {
    for (int i = 0; i < nrem; i++) { Rem *r = &rems[i]; if (r->id) fprintf(f, "%lld %lld %lld %d ", r->id, r->when, r->base, r->every); fprintf(f, "%s\n", r->text); }
    return !fflush(f) && !ferror(f);
}
// Platform files: take or release the lock, open the file (0 and *missing = 1 if there is none) or its next version, and put that in place.
static int rem_lock(int on); static FILE *rem_file(int next, int *missing); static int rem_replace(void);
enum { LOOK, CLAIM, DONE, LATER, NOW, ADD, REMOVE };
static int reminders(int what, long long id, Rem *r) {  // 1 if it worked and, for CLAIM, there is one
    long long now = time(0); int ok = 0, missing = 0; if (!rem_lock(1)) return 0;
    FILE *f = rem_file(0, &missing); if (f) ok = rem_read(f), fclose(f); else if (missing) ok = 1, nrem = 0;
    if (ok && what != LOOK) {
        Rem *q = rem_find(id);
        if (what == CLAIM) ok = rem_claim(now, r);
        if (what == DONE) ok = rem_done(id, now);
        if (what == LATER || what == NOW) { if (q) q->when = now + (what == LATER ? SNOOZE : 0); ok = q != 0; }
        if (what == ADD) ok = rem_put(*r, now);
        if (what == REMOVE) { if (q) rem_drop(q); ok = q != 0; }
        if (ok) { f = rem_file(1, &missing); ok = f && rem_write(f); if (f && fclose(f)) ok = 0; ok = ok && rem_replace(); }
    }
    rem_lock(0); return ok;
}

static void test_reminders(void) {
#ifdef _WIN32
    _putenv("TZ=EST5EDT"); _tzset();
#else
    char *was = getenv("TZ"), old[100]; snprintf(old, sizeof old, "%s", was ? was : ""); setenv("TZ", "EST5EDT,M3.2.0,M11.1.0", 1); tzset();
#endif
    struct tm d = {.tm_year = 126, .tm_mon = 11, .tm_mday = 26, .tm_hour = 14, .tm_min = 20, .tm_isdst = -1}; long long now = mktime(&d); Rem r;
    static const struct { const char *in, *text; int day, h, m, every; } good[] = {
        {"Call mom at 5 pm", "Call mom", 0, 17, 0, 0}, {"Call mom at 17:00", "Call mom", 0, 17, 0, 0}, {"call mom at 5", "call mom", 0, 17, 0, 0}, {"Lunch at 1:30", "Lunch", 1, 13, 30, 0}, {"Gym at 8", "Gym", 0, 20, 0, 0}, {"Lunch at 1:30pm", "Lunch", 1, 13, 30, 0},
        {"Gym tomorrow", "Gym", 1, 9, 0, 0}, {"Gym tomorrow at 7", "Gym", 1, 7, 0, 0}, {"Gym at 6 tomorrow", "Gym", 1, 18, 0, 0}, {"tomorrow at 06:00 go for a run", "go for a run", 1, 6, 0, 0}, {"Tea in 20 min", "Tea", 0, 14, 40, 0},
        {"in 2 hours check the oven", "check the oven", 0, 16, 20, 0}, {"Tea in 10m", "Tea", 0, 14, 30, 0}, {"Tea in an hour", "Tea", 0, 15, 20, 0}, {"Tea in half an hour", "Tea", 0, 14, 50, 0}, {"Rent in 3 days", "Rent", 3, 14, 20, 0},
        {"Drink water every hour", "Drink water", 0, 15, 20, 60}, {"Drink water every 45 minutes", "Drink water", 0, 15, 5, 45}, {"every 2 hours stretch", "stretch", 0, 16, 20, 120}, {"Pills every day at 8 am", "Pills", 1, 8, 0, 1440}, {"Pills every day at 8", "Pills", 1, 8, 0, 1440},
        {"Pills daily at 9 p.m.", "Pills", 0, 21, 0, 1440}, {"Pills at 21:00 every day", "Pills", 0, 21, 0, 1440}, {"Water plants every 3 days", "Water plants", 1, 9, 0, 4320}, {"remind me to call Zo\xc3\xab at noon", "call Zo\xc3\xab", 1, 12, 0, 0}, {"Remind me in 5 min to stretch", "stretch", 0, 14, 25, 0},
        {"  Look   at the 3 reports  at 4 PM ", "Look at the 3 reports", 0, 16, 0, 0}, {"Meet in room 5 at 3:15 pm", "Meet in room 5", 0, 15, 15, 0}, {"Sleep at midnight", "Sleep", 1, 0, 0, 0}, {"Report today at 4 pm", "Report", 0, 16, 0, 0}, {"at 5 to do list", "do list", 0, 17, 0, 0},
        {"Gym on Monday at 7", "Gym", 2, 7, 0, 0}, {"Gym Monday", "Gym", 2, 9, 0, 0}, {"Gym on mon at 6 pm", "Gym", 2, 18, 0, 0}, {"Gym at 6 pm on Monday", "Gym", 2, 18, 0, 0}, {"Gym monday 5pm", "Gym", 2, 17, 0, 0}, {"Gym every Monday at 7", "Gym", 2, 7, 0, 10080}, {"Gym at 7 am every monday", "Gym", 2, 7, 0, 10080},
        {"Gym on Mondays at 7", "Gym", 2, 7, 0, 10080}, {"every friday at 4:30 pm send the report", "send the report", 6, 16, 30, 10080}, {"on Friday to call Bob", "call Bob", 6, 9, 0, 0}, {"Match on Saturday at 5 pm", "Match", 0, 17, 0, 0}, {"Match on Saturday at 9 am", "Match", 7, 9, 0, 0}, {"Match next Saturday at 5 pm", "Match", 7, 17, 0, 0}, {"Match every Sat at 9 am", "Match", 7, 9, 0, 10080},
        {"Rent on Jan 5", "Rent", 10, 9, 0, 0}, {"Rent January 5th at 8:30", "Rent", 10, 8, 30, 0}, {"Rent on 5 Jan at noon", "Rent", 10, 12, 0, 0}, {"Rent at 6 pm on Jan 5", "Rent", 10, 18, 0, 0}, {"Christmas on Dec 25", "Christmas", 364, 9, 0, 0}, {"Party Dec 26 at 8 pm", "Party", 0, 20, 0, 0}, {"Leap on Feb 29", "Leap", 430, 9, 0, 0},
        {"Flight on Jan 5 2027 at 6 am", "Flight", 10, 6, 0, 0}, {"Flight on Jan 5, 2028", "Flight", 375, 9, 0, 0}, {"Meet Jan 5, at 3pm", "Meet", 10, 15, 0, 0}, {"Milk, eggs, bread, tomorrow at 10", "Milk, eggs, bread", 1, 10, 0, 0}, {"Order 2027 calendars at 5 pm", "Order 2027 calendars", 0, 17, 0, 0}, {"Order part 2027 at 5 pm", "Order part 2027", 0, 17, 0, 0}, {"Bins every week", "Bins", 1, 9, 0, 10080}, {"Pay every 2 weeks", "Pay", 1, 9, 0, 20160}, {"Visa in 2 weeks", "Visa", 14, 14, 20, 0}, {"Look at the sun at 5 pm", "Look at the sun", 0, 17, 0, 0}, {"Read the Sunday paper at 5 pm", "Read the Sunday paper", 0, 17, 0, 0}, {"Ask May at 5 pm", "Ask May", 0, 17, 0, 0}, {"Call every client at 5 pm", "Call every client", 0, 17, 0, 0}};
    for (size_t i = 0; i < sizeof good / sizeof *good; i++) {
        const char *bad = parse_reminder(good[i].in, now, &r); long long want = on_day(now, good[i].day, good[i].h, good[i].m);
        if (bad || strcmp(r.text, good[i].text) || r.when != want || r.every != good[i].every) { fprintf(stderr, "reminder \"%s\": %s, \"%s\", %+lld s, every %d\n", good[i].in, bad ? bad : "understood wrong", r.text, r.when - want, r.every); exit(1); }
    }
    static const char *const poor[] = {"", " ", "Call mom", "at 5 pm", "in 10 min", "Call mom at", "Call mom at 25:00", "Call mom at 5:7", "Call mom at 13 pm", "Call at 0 am", "Tea in 0 min", "Tea in 999999999999 min", "Tea in -5 min", "Tea every", "Tea every 0 hours", "Report today at 9 am", "Report today", "Read chapter 5", "remind me", "remind me to", "every day", "Tea in 99999 days",
        "Look at the sun", "Where the cat sat", "Rent on Feb 30", "Rent on Jan 0", "Rent on Jan 32", "on Monday", "every Monday at 7", "Gym on Monday at 25", "Gym on Monday at", "Gym on", "Birthday every Jan 5", "Standup every weekday at 9", "Rent every month at 9 am", "Gym on Monday and Thursday at 6", "Gym every Monday and Thursday", "Rent on Feb 30 at 5 pm", "Rent on Jan 32 at 5 pm", "Rent on 31 April at 5 pm", "Flight on Jan 5 2025 at 6 am", "Flight on Jan 5 2025", "Gym Monday, Wednesday at 6", "Gym monday wednesday at 6", "Gym Monday or Thursday at 6", "Pills every morning at 8", "Bins every other Monday"};
    for (size_t i = 0; i < sizeof poor / sizeof *poor; i++) if (!parse_reminder(poor[i], now, &r)) { fprintf(stderr, "reminder \"%s\" was accepted\n", poor[i]); exit(1); }
    char b[400], a[100]; memset(b, 'x', 399); b[399] = 0; assert(parse_reminder(b, now, &r));
    srand(5); static const char *const bits[] = {"in", "at", "every", "day", "5", "pm", "tomorrow", "20", "min", "half", "an", "hour", "a:b", "12:", ":", "remind", "me", "to", "\xff\xfe", "daily", "99999", "noon", "x", "on", "next", "monday", "fri", "jan", "29", "february", "week", "sundays"};
    for (int i = 0; i < 200000; i++) { *b = 0; for (int k = rand() % 9; k-- > 0;) strcat(b, bits[rand() % (sizeof bits / sizeof *bits)]), strcat(b, " "); if (!parse_reminder(b, now, &r)) assert(*r.text && r.when > now && r.every >= 0 && r.when == r.base); }
    parse_reminder("Pills every day at 8 am", now, &r); describe(&r, now, a, sizeof a); assert(!strcmp(a, "Tomorrow 8:00 AM, every day"));
    parse_reminder("Water every 90 min", now, &r); describe(&r, now, a, sizeof a); assert(!strcmp(a, "Today 3:50 PM, every 90 min"));
    parse_reminder("Rent in 3 days", now, &r); describe(&r, now, a, sizeof a); assert(!strcmp(a, "Tue Dec 29, 2:20 PM"));
    parse_reminder("Gym every Monday at 7", now, &r); describe(&r, now, a, sizeof a); assert(!strcmp(a, "Mon Dec 28, 7:00 AM, every week")); assert(step(r.when, r.every) == on_day(now, 9, 7, 0));
    parse_reminder("Leap on Feb 29", now, &r); describe(&r, now, a, sizeof a); assert(!strcmp(a, "Tue Feb 29, 2028, 9:00 AM"));
    // through a change of clocks: March 14, 2027
    d = (struct tm){.tm_year = 127, .tm_mon = 2, .tm_mday = 13, .tm_hour = 8, .tm_isdst = -1}; long long before = mktime(&d); assert(step(before, 1440) - before == 23 * 3600); assert(step(before, 60) - before == 3600);
    // the list: claimed once, back later, repeated ones move on and skip what was missed
    nrem = 0; Rem o, water = {.when = now - 7300, .base = now - 7300, .every = 60, .text = "water"}, call = {.when = now, .base = now, .text = "call"}; rem_put(water, now); rem_put(call, now); assert(rems[0].id != rems[1].id);
    assert(rem_claim(now, &o) && !strcmp(o.text, "water")); long long w = o.id; assert(rem_claim(now, &o) && !strcmp(o.text, "call")); assert(!rem_claim(now, &o)); assert(rem_claim(now + SNOOZE, &o));
    assert(rem_done(w, now) && nrem == 2 && rem_find(w)->when > now && rem_find(w)->when <= now + 3600 && (rem_find(w)->when - now + 7300) % 3600 == 0); assert(rem_done(rems[1].id, now) && nrem == 1 && !rem_done(12345, now) && !rem_done(0, now));
    FILE *f = tmpfile(); if (f) {  // what is written is read back; notes someone typed into the file survive; damage is never written back
        fputs("# my notes\n", f); rem_write(f); rewind(f); Rem keep = rems[0]; assert(rem_read(f) && nrem == 2 && !rems[0].id && !strcmp(rems[0].text, "# my notes") && !memcmp(&rems[1].id, &keep.id, 3 * sizeof keep.id) && rems[1].every == 60 && !strcmp(rems[1].text, "water"));
        assert(!rem_claim(now - 999999, &o)); rewind(f); memset(b, 'y', 399); for (int i = 0; i < 3; i++) fputs(b, f); rewind(f); assert(!rem_read(f)); fclose(f);
    }
    nrem = 0; for (int i = 0; i < MAXREM + 5; i++) assert(rem_put(call, now) == (i < MAXREM));
    nrem = 0;
#ifdef _WIN32
    _putenv("TZ="); _tzset();
#else
    if (was) setenv("TZ", old, 1); else unsetenv("TZ");
    tzset();
#endif
}

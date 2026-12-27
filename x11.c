// Linux, X11: window, input, menu and files. Included by rottie.c.
#include <EGL/egl.h>
#include <X11/Xatom.h>
#include <X11/Xft/Xft.h>
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <X11/extensions/Xrandr.h>
#include <X11/extensions/shape.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <locale.h>
#include <poll.h>
#include <signal.h>
#include <sys/file.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

static const char *read_file(const char *path, const unsigned char **data, size_t *size) {
    int fd = open(path, O_RDONLY | O_CLOEXEC); struct stat st;
    if (fd < 0) return "no such pet file";
    if (fstat(fd, &st) || !S_ISREG(st.st_mode) || st.st_size < 1 || st.st_size > 1 << 28) { close(fd); return "not a pet file"; }
    void *m = mmap(0, st.st_size, PROT_READ, MAP_PRIVATE, fd, 0); close(fd);
    if (m == MAP_FAILED) return "cannot read the file";
    *data = m; *size = st.st_size; return 0;
}
static void free_file(const void *data, size_t size) { munmap((void *)data, size); }
static void program_dir(char *out, size_t n) {
    ssize_t l = readlink("/proc/self/exe", out, n - 1); out[l < 0 ? 0 : l] = 0;
    char *slash = strrchr(out, '/'); if (slash) *slash = 0;
}
static int list_pets(char out[][64], int max) {
    char dir[4096]; program_dir(dir, sizeof dir - 8); strcat(dir, "/pets"); DIR *o = opendir(dir); int n = 0;
    for (struct dirent *e; o && n < max && (e = readdir(o));) {
        size_t l = strlen(e->d_name); if (l > 4 && l < 64 && !strcmp(e->d_name + l - 4, ".pet")) { memcpy(out[n], e->d_name, l - 4); out[n++][l - 4] = 0; }
    }
    if (o) closedir(o);
    return n;
}
static void platform_args(int *argc, char **argv) { (void)argc; (void)argv; }
static void complain(const char *what) { fprintf(stderr, "rottie: %s\n", what); }

static Display *X; static Window root, win; static Atom a_active, a_state, a_full, a_wa, a_hidden, a_list, a_desk, a_curdesk, a_type, a_deskwin, a_dock, a_frame, a_gtkframe, a_mate, a_leave, a_pet[32]; static int npets;
static float screen_scale(void) {  // desktops put their scale setting in Xft.dpi; 96 is 100%
    const char *v = X || (X = XOpenDisplay(0)) ? XGetDefault(X, "Xft", "dpi") : 0; float k = v ? atof(v) / 96 : 1; return k >= .5f && k <= 4 ? k : 1;
}
static int xerr(Display *x, XErrorEvent *e) { (void)x; (void)e; return 0; }  // windows we inspect may vanish at any time

static unsigned char *prop(Window w, Atom a, Atom type, unsigned long *n) {  // a list of longs, or 0
    Atom t; int f; unsigned long rest; unsigned char *p = 0; *n = 0;
    if (XGetWindowProperty(X, w, a, 0, 256, 0, type, &t, &f, n, &rest, &p) != Success) { *n = 0; return 0; }
    if (t != type || f != 32 || !*n) { if (p) XFree(p); *n = 0; return 0; }
    return p;
}
static void read_areas(void) {
    unsigned long n; long *w = (long *)prop(root, a_wa, XA_CARDINAL, &n); nareas = 0;
    for (unsigned long i = 0; w && i + 3 < n && nareas < 8; i += 4) areas[nareas++] = (Rect){w[i], w[i + 1], w[i + 2], w[i + 3]};
    if (w) XFree(w);
    if (!nareas) {  // not GNOME: use whole monitors
        int m; XRRMonitorInfo *mi = XRRGetMonitors(X, root, 1, &m);
        for (int i = 0; mi && i < m && nareas < 8; i++) areas[nareas++] = (Rect){mi[i].x, mi[i].y, mi[i].width, mi[i].height};
        if (mi) XRRFreeMonitors(mi);
    }
    if (!nareas) areas[nareas++] = (Rect){0, 0, DisplayWidth(X, DefaultScreen(X)), DisplayHeight(X, DefaultScreen(X))};
}
// ---- what the GNOME extension tells about a Wayland session, where X cannot see other windows or the pointer. Lines on stdin:
//   c X Y              the pointer            f 0|1   whether the focused window fills a screen
//   w ID,X,Y,W,H;...   the windows, topmost first
static Rect fed[64]; static unsigned long fed_id[64]; static int nfed, fed_full, fed_x, fed_y;
static void read_feed(void) {
    static char b[8192]; static int n; ssize_t got;
    while (feed && (got = read(0, b + n, sizeof b - 1 - n)) != -1) {
        if (!got) { feed = nfed = fed_full = 0; break; }  // the extension is gone
        n += got; b[n] = 0;
        for (char *e; (e = strchr(b, '\n')); n -= e + 1 - b, memmove(b, e + 1, n + 1)) {
            *e = 0; int x, y;
            if (sscanf(b, "c %d %d", &x, &y) == 2) fed_x = x, fed_y = y;
            else if (*b == 'f') fed_full = !strcmp(b, "f 1");
            else if (*b == 'w') {
                nfed = 0; unsigned long id; Rect r;
                for (char *p = b + 1; p && nfed < 64 && sscanf(p + 1, "%lu,%d,%d,%d,%d", &id, &r.x, &r.y, &r.w, &r.h) == 5; p = strchr(p + 1, ';')) if (r.w > 0 && r.h > 0 && r.w < 30000 && abs(r.x) < 100000 && abs(r.y) < 100000) fed[nfed] = r, fed_id[nfed++] = id;
            }
        }
        if (n >= (int)sizeof b - 1) n = 0;  // a line that never ends
    }
}
static int fullscreen_active(void) {
    if (feed) return fed_full;
    unsigned long n; int r = 0; Window *a = (Window *)prop(root, a_active, XA_WINDOW, &n);
    if (a && *a) { Atom *s = (Atom *)prop(*a, a_state, XA_ATOM, &n); for (unsigned long i = 0; s && i < n; i++) r |= s[i] == a_full; if (s) XFree(s); }
    if (a) XFree(a);
    return r;
}
// ---- windows it can stand on
static int window_rect(Window w, Rect *r) {  // as seen on screen: with its title bar, without its shadow
    XWindowAttributes a = {0}; Window c; int x, y; unsigned long n;
    if (!XGetWindowAttributes(X, w, &a) || a.map_state != IsViewable || !XTranslateCoordinates(X, w, root, 0, 0, &x, &y, &c)) return 0;
    *r = (Rect){x, y, a.width, a.height};
    long *g = (long *)prop(w, a_gtkframe, XA_CARDINAL, &n), *f = 0;
    if (g && n == 4) *r = (Rect){x + g[0], y + g[2], a.width - g[0] - g[1], a.height - g[2] - g[3]};
    else if ((f = (long *)prop(w, a_frame, XA_CARDINAL, &n)) && n == 4) *r = (Rect){x - f[0], y - f[2], a.width + f[0] + f[1], a.height + f[2] + f[3]};
    if (g) XFree(g);
    if (f) XFree(f);
    return 1;
}
static int has(Window w, Atom list, Atom one, Atom two) { unsigned long n; int h = 0; Atom *a = (Atom *)prop(w, list, XA_ATOM, &n); for (unsigned long i = 0; i < n; i++) h |= a[i] == one || a[i] == two; if (a) XFree(a); return h; }
static long number(Window w, Atom a) { unsigned long n; long *p = (long *)prop(w, a, XA_CARDINAL, &n), v = p ? *p : -1; if (p) XFree(p); return v; }
static int ledge_now(unsigned long id, int *x, int *y) {
    if (feed) { for (int i = 0; i < nfed; i++) if (fed_id[i] == id) { *x = fed[i].x; *y = fed[i].y; return 1; } return 0; }
    Rect r; if (!window_rect(id, &r)) return 0; *x = r.x; *y = r.y; return 1;
}
static void read_ledges(void) {
    if (feed) { for (int i = 0; i < nfed; i++) add_window(fed, i, fed_id[i]); return; }
    unsigned long n; Window *l = (Window *)prop(root, a_list, XA_WINDOW, &n); Rect r[64]; int k = 0; long desk = number(root, a_curdesk);
    for (unsigned long i = n; i-- > 0 && k < 64;) {  // the topmost window comes last
        long on = number(l[i], a_desk);
        if ((on >= 0 && on != 0xffffffffL && desk >= 0 && on != desk) || has(l[i], a_state, a_hidden, a_hidden) || has(l[i], a_type, a_deskwin, a_dock) || !window_rect(l[i], &r[k])) continue;
        add_window(r, k, l[i]); k++;
    }
    if (l) XFree(l);
}
// ---- the other pets: each owns a selection named after it and describes itself in a property
static void share(Mate m) { long v[7] = {m.to, m.x, m.y, m.st, m.dir, m.want, 0}; XChangeProperty(X, win, a_mate, XA_CARDINAL, 32, PropModeReplace, (unsigned char *)v, 7); }
static void read_mates(void) {
    static Window known[32]; static double at; double t = now(); unsigned long n;
    if (t > at) { at = t + 1; for (int i = 0; i < npets; i++) known[i] = XGetSelectionOwner(X, a_pet[i]); }
    for (int i = 0; i < npets; i++) {
        if (!known[i] || known[i] == win || nmates >= 16) continue;
        long *v = (long *)prop(known[i], a_mate, XA_CARDINAL, &n);
        if (v && n == 7) mates[nmates++] = (Mate){known[i], (unsigned)v[0], (int)v[1], (int)v[2], (int)v[3], (int)v[4], (int)v[5]};
        if (v) XFree(v);
    }
}
static void config_path(char *out, size_t n, const char *name) {
    const char *c = getenv("XDG_CONFIG_HOME"), *h = getenv("HOME");
    if (c && *c) snprintf(out, n, "%s", c); else snprintf(out, n, "%s/.config", h ? h : "");
    mkdir(out, 0700); size_t l = strlen(out); snprintf(out + l, n - l, "/snoutling-%s", name);
}
static int rem_lock(int on) {
    static int fd = -1; char p[4400]; if (!on) { close(fd); fd = -1; return 1; }
    config_path(p, sizeof p, "reminders.lock"); fd = open(p, O_RDWR | O_CREAT | O_CLOEXEC, 0600); if (fd < 0) return 0;
    if (!flock(fd, LOCK_EX)) return 1;
    close(fd); fd = -1; return 0;
}
static FILE *rem_file(int next, int *missing) { char p[4400]; config_path(p, sizeof p, next ? "reminders.new" : "reminders"); FILE *f = fopen(p, next ? "we" : "re"); if (!f) *missing = errno == ENOENT; return f; }
static int rem_replace(void) { char a[4400], b[4400]; config_path(a, sizeof a, "reminders.new"); config_path(b, sizeof b, "reminders"); return !rename(a, b); }
static FILE *mood_file(const char *mode) {
    char p[4400], name[100]; snprintf(name, sizeof name, "mood-%s", petname); config_path(p, sizeof p, name); return fopen(p, mode);
}
static void remember(const char *text) { FILE *f = mood_file("w"); if (f) { fprintf(f, "%s\n", text); fclose(f); } }
static int recall(char *text, int n) { FILE *f = mood_file("r"); if (!f) return 0; int ok = fgets(text, n, f) != 0; fclose(f); return ok; }

static void shape_input(void) {  // only the pet itself catches clicks; everything around it passes through
    XRectangle r[NCAP]; for (int i = 0; i < NCAP; i++) { float x, y, R; hit_square(i, &x, &y, &R); r[i] = (XRectangle){x - R, y - R, 2 * R, 2 * R}; }
    XShapeCombineRectangles(X, win, ShapeInput, 0, 0, r, NCAP, ShapeSet, Unsorted);
}
static float machine_busy(void) {
    static unsigned long long was[2]; unsigned long long v[8] = {0}, all = 0, idle; FILE *f = fopen("/proc/stat", "r"); if (!f) return -1;
    int n = fscanf(f, "cpu %llu %llu %llu %llu %llu %llu %llu %llu", v, v + 1, v + 2, v + 3, v + 4, v + 5, v + 6, v + 7); fclose(f); if (n < 5) return -1;
    for (int i = 0; i < 8; i++) all += v[i];
    idle = v[3] + v[4]; double da = all - was[0], di = idle - was[1]; int first = !was[0]; was[0] = all; was[1] = idle;
    return first || da <= 0 || di < 0 ? -1 : clampf(1 - di / da, 0, 1);
}
static int machine_low(void) {
    int low = 0; DIR *dir = opendir("/sys/class/power_supply"); if (!dir) return 0;
    for (struct dirent *e; (e = readdir(dir));) {
        static const char *const what[] = {"type", "scope", "status", "capacity"}; char v[4][32] = {""};  // a scope of 'Device' is a mouse or headset
        for (int i = 0; i < 4; i++) { char p[400]; snprintf(p, sizeof p, "/sys/class/power_supply/%s/%s", e->d_name, what[i]); FILE *f = fopen(p, "r"); if (f) { if (fscanf(f, "%31s", v[i]) != 1) *v[i] = 0; fclose(f); } if (!i && strcmp(v[0], "Battery")) break; }
        if (!strcmp(v[0], "Battery") && strcmp(v[1], "Device") && !strcmp(v[2], "Discharging") && *v[3] && atoi(v[3]) <= 20) low = 1;
    }
    closedir(dir); return low;
}
static int menu(int x, int y) {  // tiny modal popup; returns the chosen row or -1
    float k = screen_scale(); int n = NMENU, rh = 30 * k, mw = 184 * k, mh = n * rh + 8, sel = -1, done = 0, away = 0, been_in = 0, quiet = 0, sc = DefaultScreen(X); Rect a = area_at(x);
    x = clampf(x, a.x, a.x + a.w - mw); y = clampf(y - mh, a.y, a.y + a.h - mh);
    XSetWindowAttributes at = {.override_redirect = 1, .background_pixel = 0x26262a, .event_mask = ExposureMask};
    Window m = XCreateWindow(X, root, x, y, mw, mh, 0, CopyFromParent, InputOutput, CopyFromParent, CWOverrideRedirect | CWBackPixel | CWEventMask, &at);
    XMapRaised(X, m); XSync(X, 0);
    if (XGrabPointer(X, m, 0, ButtonPressMask | PointerMotionMask, GrabModeAsync, GrabModeAsync, None, None, CurrentTime) != GrabSuccess) { XDestroyWindow(X, m); return -1; }
    XftFont *f = XftFontOpenName(X, sc, "Ubuntu,sans-serif:size=11"); XftDraw *dr = XftDrawCreate(X, m, DefaultVisual(X, sc), DefaultColormap(X, sc));
    XftColor fg; XRenderColor rc = {0xeeee, 0xeeee, 0xeeee, 0xffff}; XftColorAllocValue(X, DefaultVisual(X, sc), DefaultColormap(X, sc), &rc, &fg);
    GC gc = XCreateGC(X, m, 0, 0);
    for (int dirty = 1; !done;) {
        if (dirty) for (int i = 0; i < n; i++) {
            XSetForeground(X, gc, i == sel ? 0x8a4b22 : 0x26262a); XFillRectangle(X, m, gc, 4, 4 + i * rh, mw - 8, rh);
            if (f) XftDrawStringUtf8(dr, &fg, f, 14 * k, 4 + i * rh + 20 * k, (const FcChar8 *)menu_item(i), strlen(menu_item(i)));
        }
        dirty = 0; XEvent e;
        if (!XPending(X)) {  // on Wayland a click outside is not seen, so it also closes when the pointer stays away
            struct pollfd pf = {ConnectionNumber(X), POLLIN, 0}; int got = poll(&pf, 1, 100); read_feed();
            int g = been_in ? 0 : 80, out = feed && (fed_x < x - g || fed_y < y - g || fed_x >= x + mw + g || fed_y >= y + mh + g);  // it opens next to the pointer
            away = out ? away + 1 : 0; been_in |= fed_x >= x && fed_y >= y && fed_x < x + mw && fed_y < y + mh; quiet = got ? 0 : quiet + 1;
            if (away > 8 || quiet > 100) done = 1;
            if (!XPending(X)) continue;
        }
        XNextEvent(X, &e);
        if (e.type == Expose && e.xexpose.window == m) dirty = 1;
        if (e.type == MotionNotify || (e.type == ButtonPress && e.xbutton.window == m)) {
            int ex = e.type == MotionNotify ? e.xmotion.x : e.xbutton.x, ey = e.type == MotionNotify ? e.xmotion.y : e.xbutton.y;
            int s = ex >= 0 && ex < mw && ey >= 4 && ey < 4 + n * rh ? (ey - 4) / rh : -1; dirty = s != sel; sel = s;
            if (e.type == ButtonPress) done = 1;
        }
    }
    XUngrabPointer(X, CurrentTime); XftDrawDestroy(dr); if (f) XftFontClose(X, f); XFreeGC(X, gc); XDestroyWindow(X, m); XFlush(X);
    return sel;
}

// ---- reminders: the bubble next to the pet, and the window to add and remove them
static int apart(void) {  // 1 in a new process of its own
    signal(SIGCHLD, SIG_IGN); if (fork()) return 0;
    signal(SIGCHLD, SIG_DFL); int n = open("/dev/null", O_RDWR); if (n >= 0) dup2(n, 0);  // not the pipe the GNOME extension writes to
    return 1;
}
static void play_sound(const char *path) {  // with whichever player there is
    if (!apart()) return;
    dup2(0, 1); dup2(0, 2); execl("/bin/sh", "sh", "-c", "pw-play \"$1\" || paplay \"$1\" || aplay -q \"$1\"", "sh", path, (char *)0); _exit(1);
}
static void open_reminders(void) {
    if (!apart()) return;
    execl("/proc/self/exe", "snoutling", "--remind", (char *)0); _exit(1);
}
typedef struct { Drawable on; XftDraw *dr; XftFont *f; GC gc; Visual *v; Colormap cm; float k; } Pen;
static Pen pen(Drawable on) {
    int sc = DefaultScreen(X); static XftFont *f; if (!f) f = XftFontOpenName(X, sc, "Ubuntu,sans-serif:size=11");
    Visual *v = DefaultVisual(X, sc); Colormap cm = DefaultColormap(X, sc); return (Pen){on, XftDrawCreate(X, on, v, cm), f, XCreateGC(X, on, 0, 0), v, cm, screen_scale()};
}
static void pen_off(Pen *p) { XftDrawDestroy(p->dr); XFreeGC(X, p->gc); }
static int wide(const Pen *p, const char *s, int n) { XGlyphInfo g; if (!p->f) return 0; XftTextExtentsUtf8(X, p->f, (const FcChar8 *)s, n, &g); return g.xOff; }
static void ink(const Pen *p, unsigned rgb, int x, int y, const char *s, int n) {  // y: the middle of the line
    XftColor c; XRenderColor rc = {(rgb >> 16) * 257, (rgb >> 8 & 255) * 257, (rgb & 255) * 257, 0xffff}; if (!p->f || !XftColorAllocValue(X, p->v, p->cm, &rc, &c)) return;
    XftDrawStringUtf8(p->dr, &c, p->f, x, y + (p->f->ascent - p->f->descent) / 2, (const FcChar8 *)s, n); XftColorFree(X, p->v, p->cm, &c);
}
static void box(const Pen *p, unsigned rgb, int x, int y, int w, int h) { XSetForeground(X, p->gc, rgb); XFillRectangle(X, p->on, p->gc, x, y, w, h); }
static int next_char(const char *s, int i) { do i++; while ((s[i] & 0xc0) == 0x80); return i; }

static Window bub; static int bub_w, bub_h, bub_split;
static void bubble(const char *text, const char *yes, const char *no, int x, int y) {  // x, y: the middle of its lower edge
    static int ox, oy; if (!text) { if (bub) XDestroyWindow(X, bub), XFlush(X); bub = 0; return; }
    if (!bub) {
        Pen p = pen(root); float k = p.k; int pad = 14 * k, room = 230 * k, lh = p.f ? p.f->height + 2 : 16, from[12], len[12], n = 0, len_all = strlen(text), w = 190 * k;
        for (int i = 0; i < len_all && n < 12; n++) {  // breaks at spaces, or anywhere in a word that is too long
            int end = i, space = 0; while (end < len_all) { int q = next_char(text, end); if (q > len_all) q = len_all; if (wide(&p, text + i, q - i) > room && end > i) break; if (text[end] == ' ') space = end; end = q; }
            if (end < len_all && space > i) end = space;
            from[n] = i; len[n] = end - i; w = fmaxf(w, wide(&p, text + i, end - i) + 2 * pad); i = end; while (text[i] == ' ') i++;
        }
        pen_off(&p); int bh = 34 * k, h = pad + n * lh + pad / 2 + bh, r = 12 * k; bub_w = w; bub_h = h; bub_split = w / 2;
        Pixmap px = XCreatePixmap(X, root, w, h, DefaultDepth(X, DefaultScreen(X))), sh = XCreatePixmap(X, root, w, h, 1); p = pen(px);
        box(&p, 0x8a4b22, 0, 0, w, h); box(&p, 0xfffdf8, 2, 2, w - 4, h - 4); for (int i = 0; i < n; i++) ink(&p, 0x26262a, pad, pad + i * lh + lh / 2, text + from[i], len[i]);
        box(&p, 0x8a4b22, 0, h - bh, w / 2, bh); box(&p, 0xe9dfd3, w / 2, h - bh, w - w / 2 - 2, bh - 2);
        ink(&p, 0xffffff, (w / 2 - wide(&p, yes, strlen(yes))) / 2, h - bh / 2, yes, strlen(yes)); ink(&p, 0x26262a, w / 2 + (w / 2 - wide(&p, no, strlen(no))) / 2, h - bh / 2, no, strlen(no)); pen_off(&p);
        GC g = XCreateGC(X, sh, 0, 0); XSetForeground(X, g, 0); XFillRectangle(X, sh, g, 0, 0, w, h); XSetForeground(X, g, 1);
        XFillRectangle(X, sh, g, r, 0, w - 2 * r, h); XFillRectangle(X, sh, g, 0, r, w, h - 2 * r); for (int i = 0; i < 4; i++) XFillArc(X, sh, g, i & 1 ? w - 2 * r - 1 : 0, i & 2 ? h - 2 * r - 1 : 0, 2 * r, 2 * r, 0, 360 * 64);
        XSetWindowAttributes at = {.override_redirect = 1, .background_pixmap = px, .event_mask = ButtonPressMask};
        bub = XCreateWindow(X, root, -w - 10, 0, w, h, 0, CopyFromParent, InputOutput, CopyFromParent, CWOverrideRedirect | CWBackPixmap | CWEventMask, &at); XStoreName(X, bub, "Snoutling reminder");
        XShapeCombineMask(X, bub, ShapeBounding, 0, 0, sh, ShapeSet); XFreeGC(X, g); XFreePixmap(X, sh); XFreePixmap(X, px); ox = oy = 1 << 30;
    }
    Rect a = area_at(x); x = clampf(x - bub_w / 2, a.x + 4, a.x + a.w - bub_w - 4); y = clampf(y - bub_h, a.y + 4, a.y + a.h - bub_h - 4);
    if (abs(x - ox) + abs(y - oy) > 2) { int first = ox == 1 << 30; XMoveWindow(X, bub, ox = x, oy = y); if (first) XMapRaised(X, bub); }  // a breathing pet does not make it tremble
}

static int remind_window(void) {
    setlocale(LC_CTYPE, ""); XSetLocaleModifiers(""); if (!X && !(X = XOpenDisplay(0))) { complain("no X display"); return 1; }
    XSetErrorHandler(xerr); root = DefaultRootWindow(X); Atom one = XInternAtom(X, "_SNOUTLING_REMINDERS", 0), bye = XInternAtom(X, "WM_DELETE_WINDOW", 0), utf8 = XInternAtom(X, "UTF8_STRING", 0), clip = XInternAtom(X, "CLIPBOARD", 0);
    Window old = XGetSelectionOwner(X, one); if (old) {  // already open: brings it to the front
        XEvent e = {.xclient = {.type = ClientMessage, .window = old, .message_type = XInternAtom(X, "_NET_ACTIVE_WINDOW", 0), .format = 32, .data.l = {2}}};
        XRaiseWindow(X, old); XSendEvent(X, root, 0, SubstructureRedirectMask | SubstructureNotifyMask, &e); XCloseDisplay(X); return 0;
    }
    enum { ROWS = 8 }; float k = screen_scale(); int w = 460 * k, pad = 16 * k, field = 36 * k, row = 30 * k, add = 64 * k, top = pad + field + 34 * k, h = top + pad, sc = DefaultScreen(X);
    Window m = XCreateSimpleWindow(X, root, (DisplayWidth(X, sc) - w) / 2, DisplayHeight(X, sc) / 3, w, h, 0, 0, 0x26262a);
    XStoreName(X, m, "Snoutling reminders"); XClassHint ch = {"snoutling", "Snoutling"}; XSetClassHint(X, m, &ch); XSetWMProtocols(X, m, &bye, 1); XSetSelectionOwner(X, one, m, CurrentTime);
    Atom type = XInternAtom(X, "_NET_WM_WINDOW_TYPE_DIALOG", 0); XChangeProperty(X, m, XInternAtom(X, "_NET_WM_WINDOW_TYPE", 0), XA_ATOM, 32, PropModeReplace, (unsigned char *)&type, 1);
    XSelectInput(X, m, ExposureMask | KeyPressMask | ButtonPressMask | FocusChangeMask); XIM im = XOpenIM(X, 0, 0, 0); XIC ic = im ? XCreateIC(im, XNInputStyle, XIMPreeditNothing | XIMStatusNothing, XNClientWindow, m, XNFocusWindow, m, (char *)0) : 0;
    char text[160] = "", note[200] = ""; double look = 0; int shown = -1, mapped = 0, first = 0;
    for (int dirty = 1;;) {
        if (now() > look) { look = now() + 1; reminders(LOOK, 0, 0); dirty = 1; }
        int n = 0, ix[MAXREM + 1]; for (int i = 0; i < nrem; i++) if (rems[i].id) ix[n++] = i;
        for (int i = 1; i < n; i++) for (int j = i; j > 0 && rems[ix[j]].when < rems[ix[j - 1]].when; j--) { int t = ix[j]; ix[j] = ix[j - 1]; ix[j - 1] = t; }  // soonest first
        first = first > n - ROWS ? n - ROWS : first; if (first < 0) first = 0;
        int rows = n < ROWS ? n : ROWS, more = n > ROWS;
        if (rows + more != shown) {
            shown = rows + more; h = top + shown * row + pad; XSizeHints z = {.flags = PMinSize | PMaxSize, .min_width = w, .max_width = w, .min_height = h, .max_height = h}; XSetWMNormalHints(X, m, &z); XResizeWindow(X, m, w, h);
            if (!mapped) mapped = 1, XMapRaised(X, m), XSync(X, 0), XSetInputFocus(X, m, RevertToParent, CurrentTime);  // for screens without a window manager; others decide themselves
        }
        if (dirty) {
            dirty = 0; Pixmap px = XCreatePixmap(X, m, w, h, DefaultDepth(X, sc)); Pen p = pen(px); Rem r; char when[100], line[300]; int fw = w - 2 * pad - add - 8 * k, tw = wide(&p, text, strlen(text)), over = tw > fw - 24 * k ? tw - (fw - 24 * k) : 0;
            box(&p, 0x26262a, 0, 0, w, h); box(&p, 0x8a4b22, pad - 2, pad - 2, fw + 4, field + 4); box(&p, 0x3a3a40, pad, pad, fw, field);
            XRectangle c = {pad + 6 * k, pad, fw - 12 * k, field}; XftDrawSetClipRectangles(p.dr, 0, 0, &c, 1);
            if (*text) ink(&p, 0xffffff, pad + 10 * k - over, pad + field / 2, text, strlen(text)); else ink(&p, 0x9a9aa2, pad + 10 * k, pad + field / 2, "Call mom at 5 pm", 16);
            XftDrawSetClip(p.dr, 0); box(&p, 0xffffff, pad + 11 * k + tw - over, pad + 8 * k, 2, field - 16 * k);
            const char *bad = parse_reminder(text, time(0), &r); int ok = *text && !bad; if (ok && !*note) describe(&r, time(0), when, sizeof when), snprintf(line, sizeof line, "%s: %s", when, r.text); else snprintf(line, sizeof line, "%s", *note ? note : *text ? bad : HINT);
            box(&p, ok ? 0x8a4b22 : 0x3a3a40, w - pad - add, pad - 2, add, field + 4); ink(&p, ok ? 0xffffff : 0x9a9aa2, w - pad - add + (add - wide(&p, "Add", 3)) / 2, pad + field / 2, "Add", 3);
            XRectangle all = {pad, 0, w - 2 * pad, h}; XftDrawSetClipRectangles(p.dr, 0, 0, &all, 1); ink(&p, ok ? 0xf0b78a : 0xb8b8c0, pad, pad + field + 18 * k, line, strlen(line));
            all.width -= 34 * k; XftDrawSetClipRectangles(p.dr, 0, 0, &all, 1);
            for (int i = 0; i < rows; i++) { const Rem *q = &rems[ix[first + i]]; describe(q, time(0), when, sizeof when); snprintf(line, sizeof line, "%s: %s", when, q->text); ink(&p, 0xeeeeee, pad, top + i * row + row / 2, line, strlen(line)); }
            XftDrawSetClip(p.dr, 0); for (int i = 0; i < rows; i++) ink(&p, 0xf0b78a, w - pad - 14 * k, top + i * row + row / 2, "\xc3\x97", 2);
            if (more) { snprintf(line, sizeof line, "%d to %d of %d, scroll for more", first + 1, first + rows, n); ink(&p, 0x9a9aa2, pad, top + rows * row + row / 2, line, strlen(line)); }
            XCopyArea(X, px, m, p.gc, 0, 0, w, h, 0, 0); pen_off(&p); XFreePixmap(X, px); XFlush(X);
        }
        if (!XPending(X)) { struct pollfd pf = {ConnectionNumber(X), POLLIN, 0}; poll(&pf, 1, 500); if (!XPending(X)) continue; }
        XEvent e; XNextEvent(X, &e); if (XFilterEvent(&e, None)) continue;
        int submit = 0; char in[200]; int got = 0;
        if (e.type == Expose) dirty = 1;
        if (e.type == FocusIn && ic) XSetICFocus(ic);
        if ((e.type == ClientMessage && (Atom)e.xclient.data.l[0] == bye) || (e.type == DestroyNotify)) break;
        if (e.type == SelectionNotify && e.xselection.property) {
            Atom t; int f; unsigned long c, rest; unsigned char *v = 0; if (!XGetWindowProperty(X, m, e.xselection.property, 0, 40, 1, utf8, &t, &f, &c, &rest, &v) && v && t == utf8) got = snprintf(in, sizeof in, "%s", v);
            if (v) XFree(v);
        }
        if (e.type == KeyPress) {
            KeySym s = 0; Status st = 0; got = ic ? Xutf8LookupString(ic, &e.xkey, in, sizeof in - 1, &s, &st) : XLookupString(&e.xkey, in, sizeof in - 1, &s, 0);
            if (got < 0 || st == XBufferOverflow) got = 0;
            in[got] = 0; if (s == XK_Escape) break;
            int ctrl = e.xkey.state & ControlMask; if (s == XK_Return || s == XK_KP_Enter) submit = 1;
            if (s == XK_BackSpace) { int l = strlen(text); while (l > 0 && (text[--l] & 0xc0) == 0x80) ; text[l] = *note = 0; dirty = 1; }
            if (ctrl && s == XK_u) *text = *note = 0, dirty = 1;
            if (ctrl && s == XK_v) XConvertSelection(X, clip, utf8, one, m, CurrentTime);
            if (ctrl || (unsigned char)*in < ' ' || *in == 127) got = 0;
        }
        if (got > 0) { for (char *c = in; *c; c++) if ((unsigned char)*c < ' ' || *c == 127) *c = ' '; if (strlen(text) + strlen(in) < sizeof text) strcat(text, in); dirty = 1; *note = 0; }
        if (e.type == ButtonPress) {
            int x = e.xbutton.x, y = e.xbutton.y, i = (y - top) / row; if (e.xbutton.button == 4 && first) first--, dirty = 1;
            if (e.xbutton.button == 5) first++, dirty = 1;
            if (e.xbutton.button == 1 && x >= w - pad - add && y < pad + field) submit = 1;
            else if (e.xbutton.button == 1 && y >= top && i < rows && x >= w - pad - 30 * k) { Rem gone = rems[ix[first + i]]; snprintf(note, sizeof note, reminders(REMOVE, gone.id, 0) ? "Removed: %s" : "Could not remove: %s", gone.text); look = 0; }
        }
        if (submit) {
            Rem r; if (!parse_reminder(text, time(0), &r)) { char when[100]; describe(&r, time(0), when, sizeof when); if (reminders(ADD, 0, &r)) snprintf(note, sizeof note, "Added: %.90s", when), *text = 0; else snprintf(note, sizeof note, "The list is full or cannot be written"); }
            look = 0; dirty = 1;
        }
    }
    XCloseDisplay(X); return 0;
}
static int platform_text(int argc, char **argv, char *out, size_t n) {  // what follows --remind
    size_t l = 0; *out = 0; int i = 1; while (i < argc && strcmp(argv[i], "--remind")) i++;
    int any = ++i < argc; for (; i < argc && l < n; i++) l += snprintf(out + l, n - l, "%s%s", l ? " " : "", argv[i]);
    return any;
}

static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }
static void nap(double s) { if (s > 0) { struct timespec t = {(time_t)s, (long)((s - (time_t)s) * 1e9)}; nanosleep(&t, 0); } }

static EGLDisplay ed; static EGLSurface sf;
static const char *platform_start(int shot) {
    if (!X && !(X = XOpenDisplay(0))) return "no X display";
    XSetErrorHandler(xerr); root = DefaultRootWindow(X);
    a_active = XInternAtom(X, "_NET_ACTIVE_WINDOW", 0); a_state = XInternAtom(X, "_NET_WM_STATE", 0); a_full = XInternAtom(X, "_NET_WM_STATE_FULLSCREEN", 0);
    a_wa = XInternAtom(X, "_GTK_WORKAREAS_D0", 0);
    a_hidden = XInternAtom(X, "_NET_WM_STATE_HIDDEN", 0); a_list = XInternAtom(X, "_NET_CLIENT_LIST_STACKING", 0); a_desk = XInternAtom(X, "_NET_WM_DESKTOP", 0); a_curdesk = XInternAtom(X, "_NET_CURRENT_DESKTOP", 0);
    a_type = XInternAtom(X, "_NET_WM_WINDOW_TYPE", 0); a_deskwin = XInternAtom(X, "_NET_WM_WINDOW_TYPE_DESKTOP", 0); a_dock = XInternAtom(X, "_NET_WM_WINDOW_TYPE_DOCK", 0);
    a_frame = XInternAtom(X, "_NET_FRAME_EXTENTS", 0); a_gtkframe = XInternAtom(X, "_GTK_FRAME_EXTENTS", 0); a_mate = XInternAtom(X, "_SNOUTLING", 0); a_leave = XInternAtom(X, "_SNOUTLING_LEAVE", 0);
    char pets[32][64], name[100]; npets = list_pets(pets, 32); int me = 0;
    for (int i = 0; i < npets; i++) { snprintf(name, sizeof name, "_SNOUTLING_PET_%s", pets[i]); a_pet[i] = XInternAtom(X, name, 0); if (!strcmp(pets[i], petname)) me = i; }

    ed = eglGetDisplay((EGLNativeDisplayType)X); eglInitialize(ed, 0, 0); eglBindAPI(EGL_OPENGL_ES_API);
    EGLint ca[] = {EGL_SURFACE_TYPE, EGL_WINDOW_BIT, EGL_RENDERABLE_TYPE, EGL_OPENGL_ES3_BIT, EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8, EGL_DEPTH_SIZE, 16, EGL_SAMPLES, 4, EGL_NONE};
    EGLConfig cf[64], cfg = 0; EGLint nc = 0; XVisualInfo vi = {0}; eglChooseConfig(ed, ca, cf, 64, &nc);
    for (int i = 0; i < nc && !cfg; i++) {
        EGLint id; eglGetConfigAttrib(ed, cf[i], EGL_NATIVE_VISUAL_ID, &id); XVisualInfo q = {.visualid = id}; int k; XVisualInfo *v = XGetVisualInfo(X, VisualIDMask, &q, &k);
        if (v) { if (v->depth == 32) cfg = cf[i], vi = *v; XFree(v); }
    }
    if (!cfg && nc) {  // Mesa before 24 (Ubuntu 22.04, Debian 12) does not list transparent visuals, but draws to them
        EGLint al = 0; for (int i = 0; i < nc && al < 8; i++) if (eglGetConfigAttrib(ed, cf[i], EGL_ALPHA_SIZE, &al) && al >= 8) cfg = cf[i];
        if (cfg && !XMatchVisualInfo(X, DefaultScreen(X), 32, TrueColor, &vi)) cfg = 0;
    }
    if (!cfg) return "no transparent OpenGL visual (is a compositor running?)";
    XSetWindowAttributes wa = {.override_redirect = 1, .colormap = XCreateColormap(X, root, vi.visual, AllocNone), .event_mask = ButtonPressMask | ButtonReleaseMask | Button1MotionMask};
    win = XCreateWindow(X, root, -W - 10, 0, W, H, 0, 32, InputOutput, vi.visual, CWOverrideRedirect | CWColormap | CWEventMask | CWBorderPixel | CWBackPixel, &wa);
    XStoreName(X, win, "Rottie"); self = win;
    if (!shot && !join) for (int i = 0; i < npets; i++) {  // take the place of every running pet
        Window o = XGetSelectionOwner(X, a_pet[i]); XEvent e = {.xclient = {.type = ClientMessage, .window = o, .message_type = a_leave, .format = 32}}; if (o) XSendEvent(X, o, 0, 0, &e);
    }
    if (!shot) XSetSelectionOwner(X, a_pet[me], win, CurrentTime);  // or only of a running copy of the same pet
    EGLint cx[] = {EGL_CONTEXT_CLIENT_VERSION, 3, EGL_NONE}; EGLContext ctx = eglCreateContext(ed, cfg, 0, cx);
    sf = eglCreateWindowSurface(ed, cfg, win, 0);
    if (!eglMakeCurrent(ed, sf, sf, ctx)) return "cannot start OpenGL ES 3";
    XRRScreenConfiguration *sc = XRRGetScreenInfo(X, root); if (sc) { float r = XRRConfigCurrentRate(sc); if (r >= 30) refresh = r; XRRFreeScreenConfigInfo(sc); }
    return 0;
}
static int platform_run(void) {
    madvise((void *)H0, petsize, MADV_DONTNEED);  // mesh and textures now live on the GPU
    XRRSelectInput(X, root, RRScreenChangeNotifyMask); XSelectInput(X, root, PropertyChangeMask);
    if (feed) fcntl(0, F_SETFL, fcntl(0, F_GETFL) | O_NONBLOCK);
    int hidden = 1, interval = -1, wx = 1 << 30, wy = 0; double check = 0;
    for (;;) {
        while (XPending(X)) {
            XEvent e; XNextEvent(X, &e);
            if (bub && e.xany.window == bub) { if (e.type == ButtonPress && e.xbutton.button == 1 && e.xbutton.y > bub_h - 40 * screen_scale()) answered(e.xbutton.x < bub_split); }
            else if (e.type == PropertyNotify && e.xproperty.atom == a_wa) areas_changed();
            else if (e.type == ButtonPress && e.xbutton.button == 1) pointer_down(e.xbutton.x_root, e.xbutton.y_root);
            else if (e.type == MotionNotify) pointer_move(e.xmotion.x_root, e.xmotion.y_root);
            else if (e.type == ButtonRelease && e.xbutton.button == 1) pointer_up(e.xbutton.x_root, e.xbutton.y_root);
            else if (e.type == ButtonPress && e.xbutton.button == 3) { if (menu_pick(menu(e.xbutton.x_root, e.xbutton.y_root))) { XCloseDisplay(X); return 0; } }
            else if (e.type == SelectionClear || (e.type == ClientMessage && e.xclient.message_type == a_leave)) return 3;  // replaced by a newer copy, which is not the same as Quit
            else XRRUpdateConfiguration(&e);
        }
        read_feed();
        double t = now();
        if (t > check) {
            check = t + 1; int fs = fullscreen_active();
            if (fs != hidden) { hidden = fs; if (hidden) XUnmapWindow(X, win), tell_end(NOW); else { XMapRaised(X, win); wx = 1 << 30; } }
            if (!hidden) XRaiseWindow(X, win);
            if (bub) XRaiseWindow(X, bub);
        }
        if (hidden) { XFlush(X); nap(1); ui.last = now(); continue; }
        if (feed) { if (wants_cursor() && d.st != HELD) cursor_at(fed_x, fed_y); }
        else if (wants_cursor()) { Window a, b; int rx_, ry_, x_, y_; unsigned m; XQueryPointer(X, root, &a, &b, &rx_, &ry_, &x_, &y_, &m); cursor_at(rx_, ry_); }
        tick();
        if (ui.frame % 6 == 1) shape_input();
        int px, py; window_pos(&px, &py);
        if (px != wx || py != wy) XMoveWindow(X, win, wx = px, wy = py);
        int want = pace(); if (want != interval) eglSwapInterval(ed, (interval = want) == 2 ? 2 : 1);
        eglSwapBuffers(ed, sf);
        // wait out the slot, waking early only for real input (vsync notices share this connection)
        double end = t + (want == 3 ? 1 / 12. : .6 * want / refresh), left;  // also guards against drivers that ignore vsync
        while (!XPending(X) && (left = end - now()) > .001) { struct pollfd pf = {ConnectionNumber(X), POLLIN, 0}; poll(&pf, 1, (int)(left * 1000)); }
    }
}

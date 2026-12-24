// Linux, X11: window, input, menu and files. Included by rottie.c.
#include <EGL/egl.h>
#include <X11/Xatom.h>
#include <X11/Xft/Xft.h>
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <X11/extensions/Xrandr.h>
#include <X11/extensions/shape.h>
#include <dirent.h>
#include <fcntl.h>
#include <poll.h>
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
static FILE *mood_file(const char *mode) {
    const char *c = getenv("XDG_CONFIG_HOME"), *h = getenv("HOME"); char p[4400];
    if (c && *c) snprintf(p, sizeof p, "%s/snoutling-mood-%s", c, petname); else snprintf(p, sizeof p, "%s/.config/snoutling-mood-%s", h ? h : "", petname);
    return fopen(p, mode);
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
    float k = screen_scale(); int n = NMENU, rh = 30 * k, mw = 170 * k, mh = n * rh + 8, sel = -1, done = 0, away = 0, been_in = 0, quiet = 0, sc = DefaultScreen(X); Rect a = area_at(x);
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
            if (e.type == PropertyNotify && e.xproperty.atom == a_wa) areas_changed();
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
            if (fs != hidden) { hidden = fs; if (hidden) XUnmapWindow(X, win); else { XMapRaised(X, win); wx = 1 << 30; } }
            if (!hidden) XRaiseWindow(X, win);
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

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
static float screen_scale(void) { return 1; }
static void complain(const char *what) { fprintf(stderr, "rottie: %s\n", what); }

static Display *X; static Window root, win; static Atom a_active, a_state, a_full, a_wa;
static int xerr(Display *x, XErrorEvent *e) { (void)x; (void)e; return 0; }  // windows we inspect may vanish at any time

static unsigned char *prop(Window w, Atom a, Atom type, unsigned long *n) {  // a list of longs, or 0
    Atom t; int f; unsigned long rest; unsigned char *p = 0; *n = 0;
    if (XGetWindowProperty(X, w, a, 0, 64, 0, type, &t, &f, n, &rest, &p) != Success) { *n = 0; return 0; }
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
static int fullscreen_active(void) {
    unsigned long n; int r = 0; Window *a = (Window *)prop(root, a_active, XA_WINDOW, &n);
    if (a && *a) { Atom *s = (Atom *)prop(*a, a_state, XA_ATOM, &n); for (unsigned long i = 0; s && i < n; i++) r |= s[i] == a_full; if (s) XFree(s); }
    if (a) XFree(a);
    return r;
}
static void shape_input(void) {  // only the pet itself catches clicks; everything around it passes through
    XRectangle r[NCAP]; for (int i = 0; i < NCAP; i++) { float x, y, R; hit_square(i, &x, &y, &R); r[i] = (XRectangle){x - R, y - R, 2 * R, 2 * R}; }
    XShapeCombineRectangles(X, win, ShapeInput, 0, 0, r, NCAP, ShapeSet, Unsorted);
}
static int menu(int x, int y) {  // tiny modal popup; returns the chosen row or -1
    int n = NMENU, rh = 30, mw = 170, mh = n * rh + 8, sel = -1, done = 0, sc = DefaultScreen(X); Rect a = area_at(x);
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
            if (f) XftDrawStringUtf8(dr, &fg, f, 14, 4 + i * rh + 20, (const FcChar8 *)menu_item(i), strlen(menu_item(i)));
        }
        dirty = 0; XEvent e; XNextEvent(X, &e);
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
    if (!(X = XOpenDisplay(0))) return "no X display";
    XSetErrorHandler(xerr); root = DefaultRootWindow(X);
    a_active = XInternAtom(X, "_NET_ACTIVE_WINDOW", 0); a_state = XInternAtom(X, "_NET_WM_STATE", 0); a_full = XInternAtom(X, "_NET_WM_STATE_FULLSCREEN", 0);
    a_wa = XInternAtom(X, "_GTK_WORKAREAS_D0", 0);

    ed = eglGetDisplay((EGLNativeDisplayType)X); eglInitialize(ed, 0, 0); eglBindAPI(EGL_OPENGL_ES_API);
    EGLint ca[] = {EGL_SURFACE_TYPE, EGL_WINDOW_BIT, EGL_RENDERABLE_TYPE, EGL_OPENGL_ES3_BIT, EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8, EGL_DEPTH_SIZE, 16, EGL_SAMPLES, 4, EGL_NONE};
    EGLConfig cf[64], cfg = 0; EGLint nc = 0; XVisualInfo vi = {0}; eglChooseConfig(ed, ca, cf, 64, &nc);
    for (int i = 0; i < nc && !cfg; i++) {
        EGLint id; eglGetConfigAttrib(ed, cf[i], EGL_NATIVE_VISUAL_ID, &id); XVisualInfo q = {.visualid = id}; int k; XVisualInfo *v = XGetVisualInfo(X, VisualIDMask, &q, &k);
        if (v) { if (v->depth == 32) cfg = cf[i], vi = *v; XFree(v); }
    }
    if (!cfg) return "no transparent OpenGL visual (is a compositor running?)";
    Atom one = XInternAtom(X, "_ROTTIE_RUNNING", 0);
    XSetWindowAttributes wa = {.override_redirect = 1, .colormap = XCreateColormap(X, root, vi.visual, AllocNone), .event_mask = ButtonPressMask | ButtonReleaseMask | Button1MotionMask};
    win = XCreateWindow(X, root, -W - 10, 0, W, H, 0, 32, InputOutput, vi.visual, CWOverrideRedirect | CWColormap | CWEventMask | CWBorderPixel | CWBackPixel, &wa);
    XStoreName(X, win, "Rottie"); if (!shot) XSetSelectionOwner(X, one, win, CurrentTime);  // a new copy replaces a running one
    EGLint cx[] = {EGL_CONTEXT_CLIENT_VERSION, 3, EGL_NONE}; EGLContext ctx = eglCreateContext(ed, cfg, 0, cx);
    sf = eglCreateWindowSurface(ed, cfg, win, 0);
    if (!eglMakeCurrent(ed, sf, sf, ctx)) return "cannot start OpenGL ES 3";
    XRRScreenConfiguration *sc = XRRGetScreenInfo(X, root); if (sc) { float r = XRRConfigCurrentRate(sc); if (r >= 30) refresh = r; XRRFreeScreenConfigInfo(sc); }
    return 0;
}
static int platform_run(void) {
    madvise((void *)H0, petsize, MADV_DONTNEED);  // mesh and textures now live on the GPU
    XRRSelectInput(X, root, RRScreenChangeNotifyMask); XSelectInput(X, root, PropertyChangeMask);
    int hidden = 1, interval = -1, wx = 1 << 30, wy = 0; double check = 0;
    for (;;) {
        while (XPending(X)) {
            XEvent e; XNextEvent(X, &e);
            if (e.type == PropertyNotify && e.xproperty.atom == a_wa) areas_changed();
            else if (e.type == ButtonPress && e.xbutton.button == 1) pointer_down(e.xbutton.x_root, e.xbutton.y_root);
            else if (e.type == MotionNotify) pointer_move(e.xmotion.x_root, e.xmotion.y_root);
            else if (e.type == ButtonRelease && e.xbutton.button == 1) pointer_up(e.xbutton.x_root, e.xbutton.y_root);
            else if (e.type == ButtonPress && e.xbutton.button == 3) { if (menu_pick(menu(e.xbutton.x_root, e.xbutton.y_root))) { XCloseDisplay(X); return 0; } }
            else if (e.type == SelectionClear) return 3;  // replaced by a newer copy, which is not the same as Quit
            else XRRUpdateConfiguration(&e);
        }
        double t = now();
        if (t > check) {
            check = t + 1; int fs = fullscreen_active();
            if (fs != hidden) { hidden = fs; if (hidden) XUnmapWindow(X, win); else { XMapRaised(X, win); wx = 1 << 30; } }
            if (!hidden) XRaiseWindow(X, win);
        }
        if (hidden) { XFlush(X); nap(1); ui.last = now(); continue; }
        if (wants_cursor()) { Window a, b; int rx_, ry_, x_, y_; unsigned m; XQueryPointer(X, root, &a, &b, &rx_, &ry_, &x_, &y_, &m); cursor_at(rx_, ry_); }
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

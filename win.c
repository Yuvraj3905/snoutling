// Windows 10 and 11: window, input, tray icon, menus and files. Included by rottie.c.
#define CLASS L"SnoutlingPet"
#define KEY L"Software\\Snoutling"
#define RUNKEY L"Software\\Microsoft\\Windows\\CurrentVersion\\Run"
enum { MSG_REPLACED = WM_APP + 1, MSG_TRAY };

static HWND win; static HDC memdc; static void *pixels; static UINT msg_taskbar;
static int quitting, off, from_login, menu_open;
static NOTIFYICONDATAW tray;

static void widen(const char *s, wchar_t *out, int n) { if (!MultiByteToWideChar(CP_UTF8, 0, s, -1, out, n)) *out = 0; }
static const char *read_file(const char *path, const unsigned char **data, size_t *size) {
    wchar_t w[4400]; widen(path, w, 4400); LARGE_INTEGER n; const char *bad = 0;
    HANDLE f = CreateFileW(w, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, 0, 0), m = 0;
    if (f == INVALID_HANDLE_VALUE) return "no such pet file";
    if (!GetFileSizeEx(f, &n) || n.QuadPart < 1 || n.QuadPart > 1 << 28) bad = "not a pet file";
    else if (!(m = CreateFileMappingW(f, 0, PAGE_READONLY, 0, 0, 0)) || !(*data = MapViewOfFile(m, FILE_MAP_READ, 0, 0, 0))) bad = "cannot read the file";
    else *size = n.QuadPart;
    if (m) CloseHandle(m);
    CloseHandle(f); return bad;
}
static void free_file(const void *data, size_t size) { (void)size; UnmapViewOfFile(data); }
static void program_path(wchar_t *out, DWORD n) { DWORD l = GetModuleFileNameW(0, out, n); out[l < n ? l : 0] = 0; }
static void program_dir(char *out, size_t n) {
    wchar_t w[1300]; program_path(w, 1300); wchar_t *slash = wcsrchr(w, L'\\'); if (slash) *slash = 0;
    if (!WideCharToMultiByte(CP_UTF8, 0, w, -1, out, n, 0, 0)) *out = 0;
}
static int list_pets(char out[][64], int max) {
    char dir[4000], pat[4100]; wchar_t w[4100]; program_dir(dir, sizeof dir); snprintf(pat, sizeof pat, "%s/pets/*.pet", dir); widen(pat, w, 4100);
    WIN32_FIND_DATAW e; int n = 0; HANDLE h = FindFirstFileW(w, &e); if (h == INVALID_HANDLE_VALUE) return 0;
    do { int l = WideCharToMultiByte(CP_UTF8, 0, e.cFileName, -1, out[n], 64, 0, 0); if (l > 5 && !strcmp(out[n] + l - 5, ".pet")) out[n++][l - 5] = 0; } while (n < max && FindNextFileW(h, &e));
    FindClose(h); return n;
}
static double now(void) { static LARGE_INTEGER f; LARGE_INTEGER t; if (!f.QuadPart) QueryPerformanceFrequency(&f); QueryPerformanceCounter(&t); return (double)t.QuadPart / f.QuadPart; }

// ---- settings
static DWORD setting(const wchar_t *name, DWORD otherwise) { DWORD v, n = sizeof v; return RegGetValueW(HKEY_CURRENT_USER, KEY, name, RRF_RT_REG_DWORD, 0, &v, &n) ? otherwise : v; }
static void set_setting(const wchar_t *name, DWORD v) { RegSetKeyValueW(HKEY_CURRENT_USER, KEY, name, REG_DWORD, &v, sizeof v); }
static int at_login(void) { return !RegGetValueW(HKEY_CURRENT_USER, RUNKEY, L"Snoutling", RRF_RT_REG_SZ, 0, 0, 0); }
static void set_at_login(int on) {
    wchar_t exe[1300], cmd[1400]; program_path(exe, 1300);
    if (!on) RegDeleteKeyValueW(HKEY_CURRENT_USER, RUNKEY, L"Snoutling");
    else { int n = _snwprintf(cmd, 1400, L"\"%ls\" --login", exe); if (n > 0 && n < 1400) RegSetKeyValueW(HKEY_CURRENT_USER, RUNKEY, L"Snoutling", REG_SZ, cmd, (n + 1) * sizeof *cmd); }
}
static void platform_args(int *argc, char **argv) {
    BOOL (WINAPI *aware)(HANDLE) = (void *)GetProcAddress(GetModuleHandleW(L"user32"), "SetProcessDpiAwarenessContext");
    if (!aware || !aware((HANDLE)-4)) SetProcessDPIAware();  // -4: per monitor, version 2
    wchar_t w[64]; char name[64]; DWORD n = sizeof w;
    if (!RegGetValueW(HKEY_CURRENT_USER, KEY, L"Pet", RRF_RT_REG_SZ, 0, w, &n) && WideCharToMultiByte(CP_UTF8, 0, w, -1, name, 64, 0, 0)) {
        char pets[32][64]; int k = list_pets(pets, 32); for (int i = 0; i < k; i++) if (!strcmp(pets[i], name)) memcpy(petname, name, sizeof petname);
    }
    for (int i = 1; i < *argc; i++) if (!strcmp(argv[i], "--login")) { from_login = 1; for (int k = i--; k < *argc; k++) argv[k] = argv[k + 1]; --*argc; }
}
static float screen_scale(void) { HDC dc = GetDC(0); int v = GetDeviceCaps(dc, LOGPIXELSY); ReleaseDC(0, dc); return v > 0 ? v / 96.f : 1; }
static void complain(const char *what) {
    HANDLE e = GetStdHandle(STD_ERROR_HANDLE); wchar_t w[300];
    if (e && e != INVALID_HANDLE_VALUE) fprintf(stderr, "snoutling: %s\n", what); else widen(what, w, 300), MessageBoxW(0, w, L"Snoutling", MB_ICONERROR);
}
static void switch_to(const char *pet) {  // the new copy asks this one to leave
    wchar_t exe[1300], cmd[1500], w[64]; program_path(exe, 1300); widen(pet, w, 64);
    RegSetKeyValueW(HKEY_CURRENT_USER, KEY, L"Pet", REG_SZ, w, (wcslen(w) + 1) * sizeof *w); set_setting(L"Off", 0);
    STARTUPINFOW si = {.cb = sizeof si}; PROCESS_INFORMATION pi;
    _snwprintf(cmd, 1500, L"\"%ls\" --pet \"%ls\" --size %d", exe, w, (int)roundf(S * 1.733f / screen_scale())); cmd[1499] = 0;
    if (CreateProcessW(exe, cmd, 0, 0, 0, 0, 0, 0, &si, &pi)) { CloseHandle(pi.hThread); CloseHandle(pi.hProcess); }
}

// ---- screens
static BOOL CALLBACK add_area(HMONITOR m, HDC dc, LPRECT r, LPARAM p) {
    (void)dc; (void)r; (void)p; MONITORINFO i = {.cbSize = sizeof i}; if (nareas >= 8 || !GetMonitorInfoW(m, &i)) return nareas < 8;
    RECT w = i.rcWork; areas[nareas++] = (Rect){w.left, w.top, w.right - w.left, w.bottom - w.top};
    if (i.dwFlags & MONITORINFOF_PRIMARY) { Rect t = areas[0]; areas[0] = areas[nareas - 1]; areas[nareas - 1] = t; }
    return TRUE;
}
static void read_areas(void) {
    nareas = 0; EnumDisplayMonitors(0, 0, add_area, 0);
    if (!nareas) areas[nareas++] = (Rect){0, 0, GetSystemMetrics(SM_CXSCREEN), GetSystemMetrics(SM_CYSCREEN)};
    DEVMODEW m = {.dmSize = sizeof m}; refresh = EnumDisplaySettingsW(0, ENUM_CURRENT_SETTINGS, &m) && m.dmDisplayFrequency >= 30 ? m.dmDisplayFrequency : 60;
}
static int fullscreen_active(void) {
    QUERY_USER_NOTIFICATION_STATE s; return SHQueryUserNotificationState(&s) == S_OK && (s == QUNS_BUSY || s == QUNS_RUNNING_D3D_FULL_SCREEN || s == QUNS_PRESENTATION_MODE);
}

// ---- menus
static int popup(HMENU m) {
    POINT p; GetCursorPos(&p); menu_open = 1; SetForegroundWindow(win);  // without this the menu would not close on an outside click
    int k = TrackPopupMenu(m, TPM_RETURNCMD | TPM_NONOTIFY | TPM_RIGHTBUTTON, p.x, p.y, 0, win, 0); PostMessageW(win, WM_NULL, 0, 0);
    DestroyMenu(m); menu_open = 0; ui.last = now(); return k;
}
static void set_off(int on) { off = on; set_setting(L"Off", on); }
static void pet_menu(void) {
    HMENU m = CreatePopupMenu(); wchar_t w[64];
    for (int i = 0; i < NMENU; i++) widen(menu_item(i), w, 64), AppendMenuW(m, MF_STRING, i + 1, w);
    if (menu_pick(popup(m) - 1)) set_off(1);
}
static void tray_menu(void) {
    HMENU m = CreatePopupMenu(); char pets[32][64]; int n = list_pets(pets, 32); wchar_t w[64];
    AppendMenuW(m, MF_STRING | (off ? 0 : MF_CHECKED), 1, L"Show my pet"); AppendMenuW(m, MF_SEPARATOR, 0, 0);
    for (int i = 0; i < n; i++) {  // 'maine-coon' -> 'Maine Coon'
        char t[64]; memcpy(t, pets[i], sizeof t);
        for (char *c = t; *c; c++) { if (*c == '-') *c = ' '; if ((c == t || c[-1] == ' ') && *c >= 'a' && *c <= 'z') *c -= 32; }
        widen(t, w, 64); AppendMenuW(m, MF_STRING, 100 + i, w); if (!strcmp(pets[i], petname)) CheckMenuRadioItem(m, 100, 100 + n, 100 + i, MF_BYCOMMAND);
    }
    AppendMenuW(m, MF_SEPARATOR, 0, 0); AppendMenuW(m, MF_STRING | (at_login() ? MF_CHECKED : 0), 2, L"Start with Windows"); AppendMenuW(m, MF_STRING, 3, L"Quit");
    int k = popup(m);
    if (k == 1) set_off(!off);
    if (k == 2) set_at_login(!at_login());
    if (k == 3) quitting = 1;
    if (k >= 100 && k < 100 + n) { if (!strcmp(pets[k - 100], petname)) set_off(0); else switch_to(pets[k - 100]); }
}

// ---- window
static LRESULT CALLBACK wndproc(HWND w, UINT msg, WPARAM wp, LPARAM lp) {
    POINT p;
    switch (msg) {
    case WM_MOUSEACTIVATE: return MA_NOACTIVATE;
    case WM_LBUTTONDOWN: GetCursorPos(&p); SetCapture(w); pointer_down(p.x, p.y); return 0;
    case WM_MOUSEMOVE: GetCursorPos(&p); pointer_move(p.x, p.y); return 0;
    case WM_LBUTTONUP: GetCursorPos(&p); pointer_up(p.x, p.y); ReleaseCapture(); return 0;
    case WM_CAPTURECHANGED: if (ui.held) { ui.down = -9; pointer_up(0, 0); } return 0;  // interrupted: drop it, and do not count a tap
    case WM_RBUTTONUP: if (!menu_open) pet_menu(); return 0;
    case WM_DISPLAYCHANGE: case WM_SETTINGCHANGE: areas_changed(); return 0;
    case WM_CLOSE: case MSG_REPLACED: quitting = 1; if (menu_open) EndMenu(); return 0;
    case MSG_TRAY: if ((lp == WM_LBUTTONUP || lp == WM_RBUTTONUP) && !menu_open) tray_menu(); return 0;
    }
    if (msg_taskbar && msg == msg_taskbar) Shell_NotifyIconW(NIM_ADD, &tray);  // the taskbar restarted
    return DefWindowProcW(w, msg, wp, lp);
}
static const char *gl_start(HINSTANCE in) {  // drawing happens off screen, so any window can own the context
    HWND w = CreateWindowExW(0, CLASS L"GL", L"", WS_POPUP, 0, 0, 1, 1, 0, 0, in, 0); HDC dc = GetDC(w);
    PIXELFORMATDESCRIPTOR pf = {.nSize = sizeof pf, .nVersion = 1, .dwFlags = PFD_DRAW_TO_WINDOW | PFD_SUPPORT_OPENGL, .iPixelType = PFD_TYPE_RGBA, .cColorBits = 32};
    static const char *bad = "this PC's graphics driver does not offer OpenGL 3.3";
    if (!SetPixelFormat(dc, ChoosePixelFormat(dc, &pf), &pf)) return bad;
    HGLRC old = wglCreateContext(dc); if (!old || !wglMakeCurrent(dc, old)) return bad;
    HGLRC (WINAPI *create)(HDC, HGLRC, const int *) = (void *)wglGetProcAddress("wglCreateContextAttribsARB"); if (!create) return bad;
    static const int want[] = {0x2091, 3, 0x2092, 3, 0x9126, 1, 0};  // version 3.3, core profile
    HGLRC gl = create(dc, 0, want); if (!gl || !wglMakeCurrent(dc, gl)) return bad;
    wglDeleteContext(old);
#define X(type, name) if (!(name = (type)(void *)wglGetProcAddress(#name))) return bad;
    GL_FUNCTIONS(X)
#undef X
    return 0;
}
static const char *platform_start(int shot) {
    HINSTANCE in = GetModuleHandleW(0);
    WNDCLASSW c = {.lpfnWndProc = wndproc, .hInstance = in, .lpszClassName = CLASS, .hCursor = LoadCursorW(0, (LPCWSTR)IDC_HAND)}, g = {.lpfnWndProc = DefWindowProcW, .hInstance = in, .lpszClassName = CLASS L"GL"};
    RegisterClassW(&c); RegisterClassW(&g);
    const char *bad = gl_start(in); if (bad || shot) return bad;
    for (HWND o; (o = FindWindowW(CLASS, 0));) {  // a new copy replaces a running one
        DWORD id = 0; GetWindowThreadProcessId(o, &id); HANDLE h = OpenProcess(SYNCHRONIZE, 0, id); PostMessageW(o, MSG_REPLACED, 0, 0);
        DWORD r = h ? WaitForSingleObject(h, 3000) : WAIT_FAILED; if (h) CloseHandle(h);
        if (r != WAIT_OBJECT_0) return "another copy is running and does not respond";
    }
    if (from_login) off = setting(L"Off", 0); else set_off(0);
    win = CreateWindowExW(WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE, CLASS, L"Snoutling", WS_POPUP, 0, 0, W, H, 0, 0, in, 0);
    BITMAPINFO bi = {.bmiHeader = {.biSize = sizeof(BITMAPINFOHEADER), .biWidth = W, .biHeight = H, .biPlanes = 1, .biBitCount = 32}};
    memdc = CreateCompatibleDC(0); HBITMAP b = CreateDIBSection(memdc, &bi, DIB_RGB_COLORS, &pixels, 0, 0);
    if (!win || !b || !SelectObject(memdc, b)) return "cannot create the window";
    target_init();
    msg_taskbar = RegisterWindowMessageW(L"TaskbarCreated");
    tray = (NOTIFYICONDATAW){.cbSize = sizeof tray, .hWnd = win, .uID = 1, .uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP, .uCallbackMessage = MSG_TRAY, .szTip = L"Snoutling desktop pet"};
    tray.hIcon = LoadImageW(in, MAKEINTRESOURCEW(1), IMAGE_ICON, GetSystemMetrics(SM_CXSMICON), GetSystemMetrics(SM_CYSMICON), 0);
    if (!tray.hIcon) tray.hIcon = LoadIconW(0, (LPCWSTR)IDI_APPLICATION);
    Shell_NotifyIconW(NIM_ADD, &tray); return 0;
}
static void present(void) {  // position and picture change together, so there is no wobble
    int x, y; window_pos(&x, &y); target_read(GL_BGRA, pixels);
    POINT at = {x, y}, zero = {0, 0}; SIZE sz = {W, H}; BLENDFUNCTION bf = {AC_SRC_OVER, 0, 255, AC_SRC_ALPHA};
    UpdateLayeredWindow(win, 0, &at, &sz, memdc, &zero, 0, &bf, ULW_ALPHA);
}
static void click_through(POINT p) {  // only the pet itself catches clicks
    int wx, wy, hit = ui.held; window_pos(&wx, &wy);
    for (int i = 0; i < NCAP && !hit; i++) { float x, y, r; hit_square(i, &x, &y, &r); hit = fabsf(p.x - wx - x) <= r && fabsf(p.y - wy - y) <= r; }
    LONG_PTR s = GetWindowLongPtrW(win, GWL_EXSTYLE), t = hit ? s & ~(LONG_PTR)WS_EX_TRANSPARENT : s | WS_EX_TRANSPARENT;
    if (t != s) SetWindowLongPtrW(win, GWL_EXSTYLE, t);
}
static int platform_run(void) {
    int hidden = 1, full = 0; double check = 0; const char *stats = getenv("SNOUTLING_STATS"); double prev = 0;
    if (stats) setvbuf(stderr, 0, _IOFBF, 1 << 16);  // writing every line at once would slow down what is being measured
    while (!quitting) {
        MSG m; while (PeekMessageW(&m, 0, 0, 0, PM_REMOVE)) { TranslateMessage(&m); DispatchMessageW(&m); }
        double t = now();
        if (t > check) { check = t + 1; full = fullscreen_active(); if (!hidden) SetWindowPos(win, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE); }
        int hide = off || full;
        if (hide) {
            if (!hidden) ShowWindow(win, SW_HIDE);
            hidden = 1; ui.last = now(); MsgWaitForMultipleObjects(0, 0, 0, off ? INFINITE : 1000, QS_ALLINPUT); continue;
        }
        POINT p; if (GetCursorPos(&p)) { if (wants_cursor()) cursor_at(p.x, p.y); click_through(p); }
        tick(); present();
        if (hidden) { hidden = 0; ShowWindow(win, SW_SHOWNOACTIVATE); }
        double drawn = now(); int want = pace(); double end = t + (want == 3 ? 1 / 12. : .6 * want / refresh), left;
        if (want < 3) for (int i = 0; i < want; i++) DwmFlush();  // waits for the next screen refresh
        double flushed = now();
        while ((left = end - now()) > .001)                       // also covers sessions where that returns at once
            if (MsgWaitForMultipleObjects(0, 0, 0, (DWORD)(left * 1000), QS_ALLINPUT) == WAIT_OBJECT_0) break;
        if (stats) { double n = now(); if (ui.frame > 60) fprintf(stderr, "%d %.2f %.2f %.2f %d %d\n", (int)d.x, (drawn - t) * 1000, (n - prev) * 1000, (flushed - drawn) * 1000, want, (int)refresh); prev = n; }
    }
    Shell_NotifyIconW(NIM_DELETE, &tray); return 0;
}

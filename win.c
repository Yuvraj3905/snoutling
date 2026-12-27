// Windows 10 and 11: window, input, tray icon, menus and files. Included by rottie.c.
#define CLASS L"SnoutlingPet"
#define KEY L"Software\\Snoutling"
#define RUNKEY L"Software\\Microsoft\\Windows\\CurrentVersion\\Run"
enum { MSG_LEAVE = WM_APP + 1, MSG_TRAY, MSG_OFF, MSG_LIST };

static HWND win; static HDC memdc; static void *pixels; static UINT msg_taskbar;
static int quitting, off, from_login, chosen, menu_open;
static int leader, away;  // one pet's process also runs the tray icon; it only hides itself when that pet is switched off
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

// ---- the file with the reminders, in %APPDATA%\\Snoutling
static void narrow(const wchar_t *w, char *out, int n) { if (!WideCharToMultiByte(CP_UTF8, 0, w, -1, out, n, 0, 0)) *out = 0; }
static HANDLE rem_mutex;
static int rem_lock(int on) {
    if (!rem_mutex) rem_mutex = CreateMutexW(0, 0, L"Local\\SnoutlingReminders");
    if (!on) return ReleaseMutex(rem_mutex);
    DWORD r = rem_mutex ? WaitForSingleObject(rem_mutex, 2000) : WAIT_FAILED; return r == WAIT_OBJECT_0 || r == WAIT_ABANDONED;
}
static int rem_path(int next, wchar_t *out) {
    wchar_t dir[900]; DWORD n = GetEnvironmentVariableW(L"APPDATA", dir, 900); if (!n || n >= 900) return 0;
    wcscat(wcscpy(out, dir), L"\\Snoutling"); CreateDirectoryW(out, 0); wcscat(out, next ? L"\\reminders.new" : L"\\reminders.txt"); return 1;
}
static FILE *rem_file(int next, int *missing) {
    wchar_t p[1000]; if (!rem_path(next, p)) return 0;
    FILE *f = _wfopen(p, next ? L"wb" : L"rb"); if (!f) *missing = GetFileAttributesW(p) == INVALID_FILE_ATTRIBUTES && GetLastError() == ERROR_FILE_NOT_FOUND;
    return f;
}
static int rem_replace(void) { wchar_t a[1000], b[1000]; return rem_path(1, a) && rem_path(0, b) && MoveFileExW(a, b, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH); }

// ---- settings
static DWORD setting(const wchar_t *name, DWORD otherwise) { DWORD v, n = sizeof v; return RegGetValueW(HKEY_CURRENT_USER, KEY, name, RRF_RT_REG_DWORD, 0, &v, &n) ? otherwise : v; }
static void set_setting(const wchar_t *name, DWORD v) { RegSetKeyValueW(HKEY_CURRENT_USER, KEY, name, REG_DWORD, &v, sizeof v); }
static int at_login(void) { return !RegGetValueW(HKEY_CURRENT_USER, RUNKEY, L"Snoutling", RRF_RT_REG_SZ, 0, 0, 0); }
static void set_at_login(int on) {
    wchar_t exe[1300], cmd[1400]; program_path(exe, 1300);
    if (!on) RegDeleteKeyValueW(HKEY_CURRENT_USER, RUNKEY, L"Snoutling");
    else { int n = _snwprintf(cmd, 1400, L"\"%ls\" --login", exe); if (n > 0 && n < 1400) RegSetKeyValueW(HKEY_CURRENT_USER, RUNKEY, L"Snoutling", REG_SZ, cmd, (n + 1) * sizeof *cmd); }
}
static HWND find_pet(const char *name) { wchar_t w[64]; widen(name, w, 64); return FindWindowW(CLASS, w); }
static int saved_pets(char out[][64]) {  // the pets that were on last time and are still installed
    wchar_t w[2100]; char all[2100], have[32][64]; DWORD n = sizeof w; int k = 0, m = list_pets(have, 32);
    if (RegGetValueW(HKEY_CURRENT_USER, KEY, L"Pets", RRF_RT_REG_SZ, 0, w, &n) || !WideCharToMultiByte(CP_UTF8, 0, w, -1, all, sizeof all, 0, 0)) return 0;
    for (char *t = strtok(all, ";"); t && k < 32; t = strtok(0, ";")) for (int i = 0; i < m; i++) if (!strcmp(have[i], t)) { memcpy(out[k++], have[i], 64); break; }
    return k;
}
static int is_on(const char *name) { return !strcmp(name, petname) ? !away : find_pet(name) != 0; }
static void save_pets(const char *add, const char *except) {  // the ones on screen now; an empty list keeps the last choice
    char have[32][64], all[2100] = ""; wchar_t w[2100]; int m = list_pets(have, 32), l = 0;
    for (int i = 0; i < m; i++) if ((is_on(have[i]) || (add && !strcmp(add, have[i]))) && (!except || strcmp(except, have[i]))) l += snprintf(all + l, sizeof all - l, "%s;", have[i]);
    if (l) { widen(all, w, 2100); RegSetKeyValueW(HKEY_CURRENT_USER, KEY, L"Pets", REG_SZ, w, (wcslen(w) + 1) * sizeof *w); }
}
static void tell_others(UINT msg, WPARAM wp) { for (HWND o = 0; (o = FindWindowExW(0, o, CLASS, 0));) if (o != win) PostMessageW(o, msg, wp, 0); }
static HWND find_leader(void) { for (HWND o = 0; (o = FindWindowExW(0, o, CLASS, 0));) if (GetPropW(o, L"Leader")) return o; return 0; }
static void remember(const char *text) {
    char k[80]; wchar_t key[80], w[80]; snprintf(k, sizeof k, "Mood %s", petname); widen(k, key, 80); widen(text, w, 80);
    RegSetKeyValueW(HKEY_CURRENT_USER, KEY, key, REG_SZ, w, (wcslen(w) + 1) * sizeof *w);
}
static int recall(char *text, int n) {
    char k[80]; wchar_t key[80], w[80]; DWORD z = sizeof w; snprintf(k, sizeof k, "Mood %s", petname); widen(k, key, 80);
    return !RegGetValueW(HKEY_CURRENT_USER, KEY, key, RRF_RT_REG_SZ, 0, w, &z) && WideCharToMultiByte(CP_UTF8, 0, w, -1, text, n, 0, 0);
}
static float machine_busy(void) {
    static ULONGLONG was[2]; FILETIME i, k, u; if (!GetSystemTimes(&i, &k, &u)) return -1;
#define T64(f) ((ULONGLONG)(f).dwHighDateTime << 32 | (f).dwLowDateTime)
    ULONGLONG all = T64(k) + T64(u), idle = T64(i); double da = (double)(all - was[0]), di = (double)(idle - was[1]); int first = !was[0]; was[0] = all; was[1] = idle;  // kernel time includes idle time
    return first || da <= 0 ? -1 : clampf(1 - di / da, 0, 1);
}
static int machine_low(void) { SYSTEM_POWER_STATUS s; return GetSystemPowerStatus(&s) && s.ACLineStatus == 0 && s.BatteryLifePercent <= 20; }  // 255: no battery
static void platform_args(int *argc, char **argv) {
    BOOL (WINAPI *aware)(HANDLE) = (void *)GetProcAddress(GetModuleHandleW(L"user32"), "SetProcessDpiAwarenessContext");
    if (!aware || !aware((HANDLE)-4)) SetProcessDPIAware();  // -4: per monitor, version 2
    char list[32][64]; if (saved_pets(list)) snprintf(petname, sizeof petname, "%s", list[0]);
    for (int i = 1; i < *argc; i++) if (!strcmp(argv[i], "--pet")) chosen = 1;
    for (int i = 1; i < *argc; i++) if (!strcmp(argv[i], "--login")) { from_login = 1; for (int k = i--; k < *argc; k++) argv[k] = argv[k + 1]; --*argc; }
}
static float screen_scale(void) { HDC dc = GetDC(0); int v = GetDeviceCaps(dc, LOGPIXELSY); ReleaseDC(0, dc); return v > 0 ? v / 96.f : 1; }
static void complain(const char *what) {
    HANDLE e = GetStdHandle(STD_ERROR_HANDLE); wchar_t w[300];
    if (e && e != INVALID_HANDLE_VALUE) fprintf(stderr, "snoutling: %s\n", what); else widen(what, w, 300), MessageBoxW(0, w, L"Snoutling", MB_ICONERROR);
}
static void add_pet(const char *pet) {  // each pet is a process of its own
    wchar_t exe[1300], cmd[1500], w[64]; program_path(exe, 1300); widen(pet, w, 64);
    STARTUPINFOW si = {.cb = sizeof si}; PROCESS_INFORMATION pi;
    _snwprintf(cmd, 1500, L"\"%ls\" --join --pet \"%ls\" --size %d", exe, w, (int)roundf(S * 1.733f / screen_scale())); cmd[1499] = 0;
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

// ---- windows it can stand on
static int window_rect(HWND w, Rect *r) {
    RECT b; if (!IsWindowVisible(w) || IsIconic(w) || DwmGetWindowAttribute(w, DWMWA_EXTENDED_FRAME_BOUNDS, &b, sizeof b)) return 0;
    *r = (Rect){b.left, b.top, b.right - b.left, b.bottom - b.top}; return r->w > 0 && r->h > 0;
}
static int ledge_now(unsigned long id, int *x, int *y) { Rect r; if (!window_rect((HWND)(UINT_PTR)id, &r)) return 0; *x = r.x; *y = r.y; return 1; }
static BOOL CALLBACK see_window(HWND w, LPARAM p) {  // topmost first
    Rect *r = (Rect *)p; int k = 0; while (k < 64 && r[k].w) k++;
    DWORD hidden = 0; wchar_t c[32] = L""; LONG_PTR ex = GetWindowLongPtrW(w, GWL_EXSTYLE); if (k == 64) return FALSE;
    if (ex & (WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW) || !GetWindowTextLengthW(w) || !window_rect(w, &r[k])) { r[k] = (Rect){0}; return TRUE; }
    DwmGetWindowAttribute(w, DWMWA_CLOAKED, &hidden, sizeof hidden); GetClassNameW(w, c, 32);  // cloaked: on another virtual desktop
    if (hidden || !wcscmp(c, L"Progman") || !wcscmp(c, L"WorkerW")) { r[k] = (Rect){0}; return TRUE; }
    add_window(r, k, (unsigned long)(UINT_PTR)w); return TRUE;
}
static void read_ledges(void) { Rect r[65] = {0}; EnumWindows(see_window, (LPARAM)r); }
// ---- the other pets describe themselves in window properties
static const wchar_t *const facts[] = {L"P0", L"P1", L"P2", L"P3", L"P4", L"P5"};
static void share(Mate m) { INT_PTR v[] = {m.to, m.x, m.y, m.st, m.dir, m.want}; for (int i = 0; i < 6; i++) SetPropW(win, facts[i], (HANDLE)v[i]); }
static void read_mates(void) {
    for (HWND o = 0; (o = FindWindowExW(0, o, CLASS, 0)) && nmates < 16;) {
        INT_PTR v[6]; if (o == win || !IsWindowVisible(o)) continue;
        for (int i = 0; i < 6; i++) v[i] = (INT_PTR)GetPropW(o, facts[i]);
        mates[nmates++] = (Mate){(unsigned long)(UINT_PTR)o, v[0], v[1], v[2], v[3], v[4], v[5]};
    }
}

// ---- reminders: the bubble next to the pet, and the window to add and remove them
static HFONT ui_font(void) { static HFONT f; if (!f) f = CreateFontW(-(int)(15 * screen_scale()), 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI"); return f; }
static HWND bub; static wchar_t bub_text[200], bub_yes[40], bub_no[40]; static int bub_w, bub_h, bub_bar;
static LRESULT CALLBACK bubproc(HWND w, UINT msg, WPARAM wp, LPARAM lp) {
    if (msg == WM_MOUSEACTIVATE) return MA_NOACTIVATE;
    if (msg == WM_LBUTTONUP) { if (GET_Y_LPARAM(lp) >= bub_h - bub_bar) answered(GET_X_LPARAM(lp) < bub_w / 2); return 0; }
    if (msg != WM_PAINT) return DefWindowProcW(w, msg, wp, lp);
    PAINTSTRUCT ps; HDC dc = BeginPaint(w, &ps); int pad = 14 * screen_scale(), y = bub_h - bub_bar; HBRUSH brown = CreateSolidBrush(RGB(138, 75, 34)), light = CreateSolidBrush(RGB(255, 253, 248)), tan = CreateSolidBrush(RGB(233, 223, 211));
    RECT all = {0, 0, bub_w, bub_h}, in = {2, 2, bub_w - 2, y}, t = {pad, pad, bub_w - pad, y}, a = {0, y, bub_w / 2, bub_h}, b = {bub_w / 2, y, bub_w - 2, bub_h - 2};
    FillRect(dc, &all, brown); FillRect(dc, &in, light); FillRect(dc, &b, tan); SelectObject(dc, ui_font()); SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, RGB(38, 38, 42)); DrawTextW(dc, bub_text, -1, &t, DT_WORDBREAK | DT_NOPREFIX | DT_EDITCONTROL); DrawTextW(dc, bub_no, -1, &b, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
    SetTextColor(dc, RGB(255, 255, 255)); DrawTextW(dc, bub_yes, -1, &a, DT_CENTER | DT_VCENTER | DT_SINGLELINE); DeleteObject(brown); DeleteObject(light); DeleteObject(tan); EndPaint(w, &ps); return 0;
}
static void play_sound(const char *path) { wchar_t w[4300]; widen(path, w, 4300); PlaySoundW(w, 0, SND_FILENAME | SND_ASYNC | SND_NODEFAULT); }
static void bubble(const char *text, const char *yes, const char *no, int x, int y) {  // x, y: the middle of its lower edge
    static int ox, oy; if (!text) { if (bub) DestroyWindow(bub); bub = 0; return; }
    int first = !bub;
    if (first) {
        static int known; HINSTANCE in = GetModuleHandleW(0); if (!known) { WNDCLASSW c = {.lpfnWndProc = bubproc, .hInstance = in, .lpszClassName = CLASS L"Bubble", .hCursor = LoadCursorW(0, (LPCWSTR)IDC_HAND)}; RegisterClassW(&c); known = 1; }
        float k = screen_scale(); int pad = 14 * k; widen(text, bub_text, 200); widen(yes, bub_yes, 40); widen(no, bub_no, 40); RECT r = {0, 0, 230 * k, 0}; HDC dc = GetDC(0); HGDIOBJ was = SelectObject(dc, ui_font());
        DrawTextW(dc, bub_text, -1, &r, DT_CALCRECT | DT_WORDBREAK | DT_NOPREFIX | DT_EDITCONTROL); SelectObject(dc, was); ReleaseDC(0, dc);
        bub_bar = 34 * k; bub_w = fmaxf(r.right + 2 * pad, 190 * k); bub_h = r.bottom + pad + pad / 2 + bub_bar;
        bub = CreateWindowExW(WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE, CLASS L"Bubble", L"Snoutling reminder", WS_POPUP, 0, 0, bub_w, bub_h, 0, 0, in, 0); if (!bub) return;
        SetWindowRgn(bub, CreateRoundRectRgn(0, 0, bub_w + 1, bub_h + 1, 24 * k, 24 * k), 0); ox = 1 << 30; oy = 0;
    }
    Rect a = area_at(x); x = clampf(x - bub_w / 2, a.x + 4, a.x + a.w - bub_w - 4); y = clampf(y - bub_h, a.y + 4, a.y + a.h - bub_h - 4);
    if (first || abs(x - ox) + abs(y - oy) > 2) SetWindowPos(bub, HWND_TOPMOST, ox = x, oy = y, 0, 0, SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW);  // a breathing pet does not make it tremble
}
static void open_reminders(void) {
    wchar_t exe[1300], cmd[1400]; program_path(exe, 1300); STARTUPINFOW si = {.cb = sizeof si}; PROCESS_INFORMATION pi; _snwprintf(cmd, 1400, L"\"%ls\" --remind", exe); cmd[1399] = 0;
    AllowSetForegroundWindow(ASFW_ANY); if (CreateProcessW(exe, cmd, 0, 0, 0, 0, 0, 0, &si, &pi)) { CloseHandle(pi.hThread); CloseHandle(pi.hProcess); }
}
static HWND rw, redit, rnote, rlist; static long long rshown[MAXREM + 1]; static int nshown = -1;
static void rlist_fill(void) {  // only when something changed, so a selection stays
    Rem *o[MAXREM + 1]; int n = 0; char when[100], line[300]; wchar_t w[300]; static char was[MAXREM + 1][300]; int changed = 0; reminders(LOOK, 0, 0);
    for (int i = 0; i < nrem; i++) if (rems[i].id) { int j = n++; while (j > 0 && o[j - 1]->when > rems[i].when) o[j] = o[j - 1], j--; o[j] = &rems[i]; }  // soonest first
    if (n != nshown) changed = 1;
    for (int i = 0; i < n; i++) { describe(o[i], time(0), when, sizeof when); snprintf(line, sizeof line, "%s: %s", when, o[i]->text); if (rshown[i] != o[i]->id || strcmp(was[i], line)) changed = 1; rshown[i] = o[i]->id; strcpy(was[i], line); }
    if (!changed) return;
    nshown = n; SendMessageW(rlist, LB_RESETCONTENT, 0, 0); for (int i = 0; i < n; i++) widen(was[i], w, 300), SendMessageW(rlist, LB_ADDSTRING, 0, (LPARAM)w);
}
static int redit_read(char *text, int n, Rem *r) { wchar_t w[400]; GetWindowTextW(redit, w, 400); narrow(w, text, n); return *text && !parse_reminder(text, time(0), r); }
static void rnote_set(const char *s) { wchar_t w[300], old[300]; widen(s, w, 300); GetWindowTextW(rnote, old, 300); if (wcscmp(w, old)) SetWindowTextW(rnote, w); }
static LRESULT CALLBACK remproc(HWND w, UINT msg, WPARAM wp, LPARAM lp) {
    char text[1300], when[100], line[300]; Rem r;
    switch (msg) {
    case WM_TIMER: rlist_fill(); return 0;
    case WM_CTLCOLORSTATIC: SetBkMode((HDC)wp, TRANSPARENT); return (LRESULT)GetSysColorBrush(COLOR_WINDOW);
    case WM_CLOSE: DestroyWindow(w); return 0;
    case WM_DESTROY: PostQuitMessage(0); return 0;
    case WM_COMMAND:
        if ((HWND)lp == redit && HIWORD(wp) == EN_CHANGE) {
            int ok = redit_read(text, sizeof text, &r); if (ok) describe(&r, time(0), when, sizeof when), snprintf(line, sizeof line, "%s: %s", when, r.text); const char *bad = *text ? parse_reminder(text, time(0), &r) : HINT; rnote_set(ok ? line : bad);
        }
        if (LOWORD(wp) == IDCANCEL) DestroyWindow(w);
        if (LOWORD(wp) == IDOK && redit_read(text, sizeof text, &r)) {
            describe(&r, time(0), when, sizeof when); if (reminders(ADD, 0, &r)) snprintf(line, sizeof line, "Added: %s", when), SetWindowTextW(redit, L""); else snprintf(line, sizeof line, "The list is full or cannot be written");
            rnote_set(line); rlist_fill(); SetFocus(redit);
        }
        if (LOWORD(wp) == 3) { int i = SendMessageW(rlist, LB_GETCURSEL, 0, 0); if (i >= 0 && i < nshown) rnote_set(reminders(REMOVE, rshown[i], 0) ? "Removed" : "Could not remove it"), rlist_fill(); else rnote_set("Click a reminder in the list first"); }
        return 0;
    }
    return DefWindowProcW(w, msg, wp, lp);
}
static int remind_window(void) {
    HWND old = FindWindowW(CLASS L"Reminders", 0); if (old) { ShowWindow(old, SW_RESTORE); SetForegroundWindow(old); return 0; }
    HINSTANCE in = GetModuleHandleW(0); WNDCLASSW c = {.lpfnWndProc = remproc, .hInstance = in, .lpszClassName = CLASS L"Reminders", .hCursor = LoadCursorW(0, (LPCWSTR)IDC_ARROW), .hbrBackground = (HBRUSH)(COLOR_WINDOW + 1), .hIcon = LoadIconW(in, MAKEINTRESOURCEW(1))}; RegisterClassW(&c);
    float k = screen_scale(); RECT r = {0, 0, 480 * k, 330 * k}; DWORD st = WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX; AdjustWindowRect(&r, st, 0); int w = r.right - r.left, h = r.bottom - r.top;
    rw = CreateWindowExW(WS_EX_CONTROLPARENT, CLASS L"Reminders", L"Snoutling reminders", st, (GetSystemMetrics(SM_CXSCREEN) - w) / 2, (GetSystemMetrics(SM_CYSCREEN) - h) / 3, w, h, 0, 0, in, 0); if (!rw) return 1;
#define PART(cls, text, style, x, y, w, h, id) CreateWindowExW(0, cls, text, WS_CHILD | WS_VISIBLE | (style), (int)((x) * k), (int)((y) * k), (int)((w) * k), (int)((h) * k), rw, (HMENU)(INT_PTR)(id), in, 0)
    redit = PART(L"EDIT", L"", WS_BORDER | WS_TABSTOP | ES_AUTOHSCROLL, 16, 16, 364, 28, 10); HWND add = PART(L"BUTTON", L"Add", WS_TABSTOP | BS_DEFPUSHBUTTON, 390, 15, 74, 30, IDOK);
    rnote = PART(L"STATIC", L"", SS_NOPREFIX | SS_ENDELLIPSIS, 16, 52, 448, 22, 11); rlist = PART(L"LISTBOX", L"", WS_BORDER | WS_TABSTOP | WS_VSCROLL | LBS_NOINTEGRALHEIGHT, 16, 80, 448, 192, 12); HWND del = PART(L"BUTTON", L"Remove", WS_TABSTOP, 374, 284, 90, 30, 3);
    HWND all[] = {redit, add, rnote, rlist, del}; for (int i = 0; i < 5; i++) SendMessageW(all[i], WM_SETFONT, (WPARAM)ui_font(), 1);
    SendMessageW(redit, EM_LIMITTEXT, 159, 0); SendMessageW(redit, 0x1501, 1, (LPARAM)L"Call mom at 5 pm"); rnote_set(HINT); rlist_fill();  // 0x1501: the gray example text
    SetTimer(rw, 1, 1000, 0); ShowWindow(rw, SW_SHOW); SetForegroundWindow(rw); SetFocus(redit);
    for (MSG m; GetMessageW(&m, 0, 0, 0) > 0;) if (!IsDialogMessageW(rw, &m)) { TranslateMessage(&m); DispatchMessageW(&m); }
    return 0;
}
static int platform_text(int argc, char **argv, char *out, size_t n) {  // what follows --remind, from the wide command line: argv has lost foreign letters
    (void)argc; (void)argv; int k = 0, i = 1; size_t l = 0; *out = 0; wchar_t **w = CommandLineToArgvW(GetCommandLineW(), &k); if (!w) return 0;
    while (i < k && wcscmp(w[i], L"--remind")) i++;
    int any = ++i < k; for (; i < k && l < n; i++) { char t[400]; narrow(w[i], t, sizeof t); l += snprintf(out + l, n - l, "%s%s", l ? " " : "", t); }
    LocalFree(w); return any;
}

// ---- menus
static int popup(HMENU m) {
    POINT p; GetCursorPos(&p); menu_open = 1; SetForegroundWindow(win);  // without this the menu would not close on an outside click
    int k = TrackPopupMenu(m, TPM_RETURNCMD | TPM_NONOTIFY | TPM_RIGHTBUTTON, p.x, p.y, 0, win, 0); PostMessageW(win, WM_NULL, 0, 0);
    DestroyMenu(m); menu_open = 0; ui.last = now(); return k;
}
static void set_off(int on) { off = on; set_setting(L"Off", on); tell_others(MSG_OFF, on); }
static void hide_me(void) {  // only this pet; the last one switches everything off instead, so the choice is kept
    int others = 0; for (HWND o = 0; (o = FindWindowExW(0, o, CLASS, 0));) others += o != win && !GetPropW(o, L"Away");
    if (!others) { HWND l = find_leader(); if (leader) set_off(1); else if (l) PostMessageW(l, MSG_OFF, 1, 1); return; }
    if (leader) { away = 1; SetPropW(win, L"Away", (HANDLE)1); save_pets(0, petname); } else quitting = 1;
}
static void pet_menu(void) {
    HMENU m = CreatePopupMenu(); wchar_t w[64];
    for (int i = 0; i < NMENU; i++) widen(menu_item(i), w, 64), AppendMenuW(m, MF_STRING, i + 1, w);
    if (menu_pick(popup(m) - 1)) hide_me();
}
// Groups for the menu, from pets/categories.txt: one "Title: pet pet ..." per line. group[i] is the title of pet i, or -1.
static int read_groups(char pets[][64], int n, char title[][64], int *group) {
    char path[4100], dir[4000]; const unsigned char *t; size_t size; int k = 0; for (int i = 0; i < n; i++) group[i] = -1;
    program_dir(dir, sizeof dir); snprintf(path, sizeof path, "%s/pets/categories.txt", dir); if (read_file(path, &t, &size)) return 0;
    for (size_t a = 0, b; a < size && k < 16; a = b + 1) {
        for (b = a; b < size && t[b] != '\n'; b++) ;
        size_t c = a; while (c < b && t[c] != ':') c++;
        if (c == b || c == a || c - a > 63) continue;
        int used = 0; memcpy(title[k], t + a, c - a); title[k][c - a] = 0;
        for (size_t p = c + 1, e; p < b; p = e + 1) {
            for (e = p; e < b && t[e] != ' ' && t[e] != '\r' && t[e] != '\t'; e++) ;
            for (int i = 0; i < n; i++) if (group[i] < 0 && e > p && strlen(pets[i]) == e - p && !memcmp(pets[i], t + p, e - p)) group[i] = k, used = 1;
        }
        k += used;
    }
    free_file(t, size); return k;
}
static void tray_menu(void) {
    HMENU m = CreatePopupMenu(); char pets[32][64]; int n = list_pets(pets, 32); wchar_t w[64];
    AppendMenuW(m, MF_STRING | (off ? 0 : MF_CHECKED), 1, L"Show my pets"); AppendMenuW(m, MF_SEPARATOR, 0, 0);
    char title[17][64]; int group[32], k = read_groups(pets, n, title, group); snprintf(title[k], 64, "More");
    for (int i = 0; i < n; i++) if (group[i] < 0) group[i] = k;
    for (int g = 0; g <= k; g++) for (int i = 0, first = 1; i < n; i++) {  // 'maine-coon' -> 'Maine Coon'
        if (group[i] != g) continue;
        if (first && k) { if (g) AppendMenuW(m, MF_SEPARATOR, 0, 0); widen(title[g], w, 64); AppendMenuW(m, MF_STRING | MF_GRAYED, 0, w); }
        first = 0;
        char t[64]; memcpy(t, pets[i], sizeof t);
        for (char *c = t; *c; c++) { if (*c == '-') *c = ' '; if ((c == t || c[-1] == ' ') && *c >= 'a' && *c <= 'z') *c -= 32; }
        widen(t, w, 64); AppendMenuW(m, MF_STRING | (is_on(pets[i]) ? MF_CHECKED : 0), 100 + i, w);
    }
    AppendMenuW(m, MF_SEPARATOR, 0, 0); AppendMenuW(m, MF_STRING | (at_login() ? MF_CHECKED : 0), 2, L"Start with Windows"); AppendMenuW(m, MF_STRING, 3, L"Quit");
    k = popup(m);
    if (k == 1) set_off(!off);
    if (k == 2) set_at_login(!at_login());
    if (k == 3) { save_pets(0, 0); tell_others(MSG_LEAVE, 0); quitting = 1; }
    if (k >= 100 && k < 100 + n) {
        const char *p = pets[k - 100]; int me = !strcmp(p, petname);
        if (off && is_on(p)) set_off(0);
        else if (is_on(p)) {
            int others = 0; for (int i = 0; i < n; i++) others += i != k - 100 && is_on(pets[i]);
            if (me || !others) { if (me) hide_me(); else set_off(1); }  // the last one stays chosen
            else { save_pets(0, p); PostMessageW(find_pet(p), MSG_LEAVE, 0, 0); }
        }
        else { if (off) set_off(0); if (me) { away = 0; RemovePropW(win, L"Away"); save_pets(0, 0); } else { save_pets(p, 0); add_pet(p); } }
    }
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
    case MSG_OFF: if (lp) set_off(wp); else off = wp; return 0;
    case MSG_LIST: save_pets(0, 0); return 0;
    case WM_CLOSE: case MSG_LEAVE: quitting = 1; if (menu_open) EndMenu(); return 0;
    case MSG_TRAY: if ((lp == WM_LBUTTONUP || lp == WM_RBUTTONUP) && !menu_open) tray_menu(); return 0;
    }
    if (leader && msg_taskbar && msg == msg_taskbar) Shell_NotifyIconW(NIM_ADD, &tray);  // the taskbar restarted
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
static void lead(void) {
    HINSTANCE in = GetModuleHandleW(0); leader = 1; SetPropW(win, L"Leader", (HANDLE)1);
    msg_taskbar = RegisterWindowMessageW(L"TaskbarCreated");
    tray = (NOTIFYICONDATAW){.cbSize = sizeof tray, .hWnd = win, .uID = 1, .uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP, .uCallbackMessage = MSG_TRAY, .szTip = L"Snoutling desktop pet"};
    tray.hIcon = LoadImageW(in, MAKEINTRESOURCEW(1), IMAGE_ICON, GetSystemMetrics(SM_CXSMICON), GetSystemMetrics(SM_CYSMICON), 0);
    if (!tray.hIcon) tray.hIcon = LoadIconW(0, (LPCWSTR)IDI_APPLICATION);
    Shell_NotifyIconW(NIM_ADD, &tray);
}
static const char *platform_start(int shot) {
    HINSTANCE in = GetModuleHandleW(0);
    WNDCLASSW c = {.lpfnWndProc = wndproc, .hInstance = in, .lpszClassName = CLASS, .hCursor = LoadCursorW(0, (LPCWSTR)IDC_HAND)}, g = {.lpfnWndProc = DefWindowProcW, .hInstance = in, .lpszClassName = CLASS L"GL"};
    RegisterClassW(&c); RegisterClassW(&g);
    const char *bad = gl_start(in); if (bad || shot) return bad;
    HWND o; wchar_t title[64]; widen(petname, title, 64);
    while ((o = FindWindowW(CLASS, join ? title : 0))) {  // take the place of every running pet, or only of the same one
        DWORD id = 0; GetWindowThreadProcessId(o, &id); HANDLE h = OpenProcess(SYNCHRONIZE, 0, id); PostMessageW(o, MSG_LEAVE, 0, 0);
        DWORD r = h ? WaitForSingleObject(h, 3000) : WAIT_FAILED; if (h) CloseHandle(h);
        if (r != WAIT_OBJECT_0) return "another copy is running and does not respond";
    }
    if (from_login || join) off = setting(L"Off", 0); else set_off(0);
    win = CreateWindowExW(WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE, CLASS, title, WS_POPUP, 0, 0, W, H, 0, 0, in, 0);
    BITMAPINFO bi = {.bmiHeader = {.biSize = sizeof(BITMAPINFOHEADER), .biWidth = W, .biHeight = H, .biPlanes = 1, .biBitCount = 32}};
    memdc = CreateCompatibleDC(0); HBITMAP b = CreateDIBSection(memdc, &bi, DIB_RGB_COLORS, &pixels, 0, 0);
    if (!win || !b || !SelectObject(memdc, b)) return "cannot create the window";
    self = (unsigned long)(UINT_PTR)win; target_init(); if (!find_leader()) lead(); else PostMessageW(find_leader(), MSG_LIST, 0, 0);
    if (!join && !chosen) { char list[32][64]; int n = saved_pets(list); for (int i = 0; i < n; i++) if (strcmp(list[i], petname)) add_pet(list[i]); }
    else if (!join) save_pets(petname, 0);
    return 0;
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
    int hidden = 1, full = 0; double check = 0; const char *stats = getenv("SNOUTLING_LOG"); double prev = 0;
    if (stats) setvbuf(stderr, 0, _IOFBF, 1 << 16);  // writing every line at once would slow down what is being measured
    while (!quitting) {
        MSG m; while (PeekMessageW(&m, 0, 0, 0, PM_REMOVE)) { TranslateMessage(&m); DispatchMessageW(&m); }
        double t = now();
        if (t > check) { check = t + 1; full = fullscreen_active(); if (!leader && !find_leader() && FindWindowW(CLASS, 0) == win) lead(); if (!hidden) SetWindowPos(win, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE); }
        int hide = off || full || away;
        if (hide) {
            if (!hidden) ShowWindow(win, SW_HIDE), tell_end(NOW);
            hidden = 1; ui.last = now(); MsgWaitForMultipleObjects(0, 0, 0, leader && off ? INFINITE : 1000, QS_ALLINPUT); continue;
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
    if (leader) Shell_NotifyIconW(NIM_DELETE, &tray);
    else { HWND l = find_leader(); DestroyWindow(win); if (l && !off) PostMessageW(l, MSG_LIST, 0, 0); }
    return 0;
}

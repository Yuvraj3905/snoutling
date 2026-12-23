#!/usr/bin/env python3
"""Runs the Quick Settings extension in real GNOME Shells, one container per version, with a Wayland session and no screen. Needs Docker.
usage: tests/extension.py [FEDORA_RELEASE...]   40 = GNOME 46, 41 = 47, 42 = 48, 43 = 49, 44 = 50, 45 = 51"""
import concurrent.futures as cf, json, os, re, shutil, subprocess as sp, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); RELEASES = "40 41 42 43 44 45".split()
IMAGE = """ARG V
FROM fedora:${V}
RUN dnf -y --setopt=install_weak_deps=False install gnome-shell xorg-x11-server-Xwayland mesa-dri-drivers mesa-libEGL mesa-libGLES \\
    libXft libXrandr xwininfo xprop dbus-daemon python3-dbusmock procps-ng zenity adwaita-icon-theme google-noto-sans-fonts
"""

def outside(v):  # build once, then run this same file inside
    b = sp.run(["docker", "build", "-q", "-t", f"snoutling-gnome:{v}", "--build-arg", f"V={v}", "-"], input=IMAGE, text=True, capture_output=True)
    if b.returncode: return f"FAIL  Fedora {v}: no image: {b.stderr[-300:]}\n"
    out = f"{ROOT}/dist/extension-{v}"; os.makedirs(out, exist_ok=True)
    try: r = sp.run(["docker", "run", "--rm", "-v", f"{ROOT}:/src:ro", "-v", f"{out}:/out", f"snoutling-gnome:{v}", "python3", "/src/tests/extension.py", "--inside"], text=True, capture_output=True, timeout=280)
    except sp.TimeoutExpired as e: return f"FAIL  Fedora {v}: took too long\n{(e.stdout or b'').decode()}"
    return r.stdout + (f"FAIL  Fedora {v}: {r.stderr[-600:]}\n" if r.returncode and "FAIL" not in r.stdout else "")

UUID = "rottie@desktop-pet"; HOME = "/tmp/home"; EXT = f"{HOME}/.local/share/gnome-shell/extensions/{UUID}"; CONF = f"{HOME}/.config/"
STUB = """#!/bin/bash
echo "$@" >> /tmp/started; trap 'exit 0' USR1; trap 'exit 1' USR2; while :; do sleep .05; done
"""

class Shell:
    fails = 0
    def check(s, ok, what): print(f"{'PASS' if ok else 'FAIL'}  GNOME {s.version}: {what}", flush=True); s.fails += not ok
    def js(s, code):  # evaluated by the shell itself; allowed only in its unsafe mode
        o = sp.run(["gdbus", "call", "--session", "-d", "org.gnome.Shell", "-o", "/org/gnome/Shell", "-m", "org.gnome.Shell.Eval", code], capture_output=True, text=True).stdout.strip()
        m = re.fullmatch(r"\((true|false), (['\"])(.*)\2\)", o, re.S)
        if not m or m[1] == "false": raise RuntimeError(f"{code[:80]}: {o}")
        t = m[3].encode().decode("unicode_escape"); return json.loads(t) if t else None
    def until(s, f, t=6):
        end = time.time() + t
        while time.time() < end:
            try:
                v = f()
                if v: return v
            except RuntimeError: pass
            time.sleep(.1)
        return False
    def start(s):
        s.log = open("/tmp/shell.log", "w"); s.p = sp.Popen(["gnome-shell", "--headless", "--wayland", "--virtual-monitor", "1600x900", "--unsafe-mode"], stdout=s.log, stderr=s.log)
        s.until(lambda: s.js("Main.layoutManager._startingUp === false"), 40)
        time.sleep(1)
        s.until(lambda: s.js("Main.overview.visible && Main.overview.hide(), !Main.overview.visible && !Main.overview.animationInProgress"), 15)
        s.js(f"global.pet = Main.extensionManager.lookup('{UUID}'), 1")
    def ext(s): return "global.pet.stateObj"
    def running(s): return s.js("[...global.pet.stateObj._running.keys()].sort()")
    def pid(s, pet): return int(s.js(f"global.pet.stateObj._running.get('{pet}').get_identifier()"))
    def ui(s): return s.js("(e => [e._toggle.checked, e._toggle.subtitle, e._indicator.icon.opacity, [...e._items].filter(([p, i]) => i._ornament === 'CHECK' || i._ornament === 1 || i._ornament === 2).map(([p]) => p)])(global.pet.stateObj)")
    def tick(s, pet): s.js(f"global.pet.stateObj._items.get('{pet}').activate(null), 1")
    def toggle(s): s.js("global.pet.stateObj._toggle.emit('clicked', 1), 1")
    def saved(s): return open(CONF + "rottie-pet").read().split() if os.path.exists(CONF + "rottie-pet") else None
    def off(s): return os.path.exists(CONF + "rottie-off")
    def shot(s, name): sp.run(["gdbus", "call", "--session", "-d", "org.gnome.Shell.Screenshot", "-o", "/org/gnome/Shell/Screenshot", "-m", "org.gnome.Shell.Screenshot.Screenshot", "false", "false", f"/out/{name}.png"], capture_output=True)

    def logic(s):  # with a stand-in for the pet program
        dog, cat, fox = "rottweiler", "maine-coon", "arctic-wolf"
        s.check(s.until(lambda: s.js("global.pet.state") == 1), f"extension loads ({s.js('String(global.pet.error)')})")
        s.check(s.until(lambda: s.running() == [dog]), "starts the default pet at login"); s.check(s.ui()[:3] == [True, "Rottweiler", 255], f"switch and paw are on: {s.ui()}")
        s.check(open("/tmp/started").read().split("\n")[0] == f"--join --pet {dog}", "launch command")
        s.js("Main.panel.statusArea.quickSettings.menu.open(), global.pet.stateObj._toggle.menu.open(), 1"); time.sleep(.6)
        s.tick(cat); s.tick(fox); time.sleep(.3)
        s.check(s.running() == [fox, cat, dog] and s.saved() == [dog, cat, fox], f"ticking adds pets: {s.running()} saved {s.saved()}")
        s.check(s.ui() == [True, "3 pets", 255, [fox, cat, dog]], f"check marks and subtitle: {s.ui()}"); s.check(s.js("global.pet.stateObj._toggle.menu.isOpen"), "menu stays open while ticking"); s.shot("menu")
        s.js("Main.panel.statusArea.quickSettings.menu.close(), 1")
        old = s.pid(cat); s.tick(cat); s.check(s.until(lambda: not os.path.exists(f"/proc/{old}")) and s.running() == [fox, dog], "unticking stops only that pet")
        os.kill(s.pid(fox), 10); s.check(s.until(lambda: s.running() == [dog]) and s.saved() == [dog] and not s.off(), "Quit in a pet's menu unticks it")
        os.kill(s.pid(dog), 10); s.check(s.until(lambda: s.ui()[:3] == [False, "Rottweiler", 110]) and s.saved() == [dog] and s.off(), f"last Quit switches off and remembers the pet: {s.ui()}")
        s.toggle(); s.check(s.running() == [dog] and not s.off(), "the switch brings it back"); s.tick(dog); s.check(not s.running() and s.off() and s.saved() == [dog], "unticking the last one does the same")
        s.tick(cat); s.tick(dog); s.toggle(); s.check(not s.running() and s.off() and s.saved() == [cat, dog] and s.ui()[1] == "2 pets", f"switching off remembers all: {s.ui()}")
        s.toggle(); s.check(s.running() == [cat, dog], "switching on brings all back")
        os.kill(s.pid(cat), 12); s.check(s.until(lambda: s.running() == [dog]) and s.saved() == [cat, dog] and not s.off(), "a crash does not change the saved choice")
        # a screen lock disables extensions and enables them again
        pids = [s.pid(dog)]; s.js("global.pet.stateObj.disable(), 1"); s.check(s.until(lambda: not any(os.path.exists(f"/proc/{p}") for p in pids)) and s.saved() == [cat, dog] and not s.off(), "disabling stops pets and keeps the choice")
        s.js("global.pet.stateObj.enable(), 1"); s.check(s.running() == [cat, dog], "enabling again restores them")
        s.js("global.pet.stateObj.disable(), 1"); open(CONF + "rottie-pet", "w").write("maine-coon"); s.js("global.pet.stateObj.enable(), 1"); s.check(s.running() == [cat], "an old choice file with one name works")
        s.js("global.pet.stateObj.disable(), 1"); open(CONF + "rottie-pet", "w").write("nope\n../x\n"); s.js("global.pet.stateObj.enable(), 1"); s.check(s.running() == [dog], "unknown names fall back to the default")
        s.js("global.pet.stateObj.disable(), 1"); open(CONF + "rottie-off", "w"); s.js("global.pet.stateObj.enable(), 1"); s.check(not s.running() and s.ui()[2] == 110, "stays off when it was off"); s.js("global.pet.stateObj.disable(), 1"); os.remove(CONF + "rottie-off")

    # ---- the real pet, moved and clicked by a pointer inside the shell
    def mouse(s, *acts):
        s.js("global.ptr ??= (imports.gi.Clutter.get_default_backend?.() ?? global.stage.get_context().get_backend()).get_default_seat().create_virtual_device(imports.gi.Clutter.InputDeviceType.POINTER_DEVICE), 1")
        t = "imports.gi.GLib.get_monotonic_time()"
        for a in acts:
            if isinstance(a, tuple): s.js(f"global.ptr.notify_absolute_motion({t}, {a[0]}, {a[1]}), 1")
            else: b, d = a[:-1], a[-1]; s.js(f"global.ptr.notify_button({t}, {b}, imports.gi.Clutter.ButtonState.{'PRESSED' if d == '+' else 'RELEASED'}), 1")
            time.sleep(.06)
    def states(s): s.log.flush(); return re.findall(r"^state (\w+)$", open("/tmp/shell.log").read(), re.M)
    def head(s): h = re.findall(r"^head (-?\d+) (-?\d+)$", open("/tmp/shell.log").read(), re.M); return tuple(map(int, h[-1])) if h else None
    def box(s): return s.js("(a => a && [a.x, a.y, a.width, a.height])(global.get_window_actors().find(a => a.meta_window.title === 'Rottie'))")
    def body(s): x, y, w, h = s.box(); return x + w / 2, y + h * .62
    def x(s, *a): return sp.run(a, env=s.xenv, capture_output=True, text=True).stdout
    def popup(s): return re.search(r"0x\w+.* 170x158\+-?\d+\+-?\d+\s+\+(-?\d+)\+(-?\d+)", s.x("xwininfo", "-root", "-children"))
    def rightclick(s):  # it may walk away while being aimed at
        for _ in range(5):
            s.still(); s.mouse(s.body(), "3+", "3-"); time.sleep(.6); m = s.popup()
            if m: return m
            s.mouse((800, 40), "1+", "1-"); time.sleep(.5)  # closes whatever opened instead
    def still(s): s.until(lambda: s.states()[-1] in ("idle", "sit", "lie"), 9)

    def real(s):
        shutil.copy("/src/rottie", EXT); open(CONF + "rottie-pet", "w").write("rottweiler\n"); s.js("global.pet.stateObj.enable(), 1")
        if not s.until(lambda: s.box() and s.head(), 20): s.check(False, f"the pet appears; running {s.running()}"); return
        env = dict(l.split("=", 1) for l in open(f"/proc/{s.pid('rottweiler')}/environ").read().split("\0") if "=" in l); s.xenv = dict(os.environ, **{k: v for k, v in env.items() if k in ("DISPLAY", "XAUTHORITY")})
        x, y, w, h = s.box(); s.check(900 <= y + h <= 920, f"the pet appears at the bottom of the screen ({x},{y} {w}x{h})")
        win = sp.Popen(["zenity", "--info", "--text=a Wayland window", "--width=1500", "--height=800"], env=dict(os.environ, WAYLAND_DISPLAY=env.get("WAYLAND_DISPLAY", "wayland-0"), GDK_BACKEND="wayland"), stdout=sp.DEVNULL, stderr=sp.DEVNULL)
        up = s.until(lambda: s.js("global.get_window_actors().some(a => a.meta_window.get_client_type() === 0)"), 10); s.js("global.get_window_actors().filter(a => a.meta_window.get_client_type() === 0).forEach(a => a.meta_window.maximize?.(3)), 1"); time.sleep(2)
        s.check(up and s.js("global.get_window_actors().at(-1).meta_window.title") == "Rottie", f"stays above a Wayland window: {s.js('global.get_window_actors().map(a => a.meta_window.title)')}"); s.shot("over-window")
        print("INFO ", s.version, "root:", s.x("xprop", "-root", "_GTK_WORKAREAS_D0", "_NET_ACTIVE_WINDOW", "_NET_WORKAREA", "_NET_CLIENT_LIST_STACKING").replace("\n", " | "))
        s.still(); n = len(s.states()); x, y, w, h = s.box(); print("INFO ", s.version, "pet", s.box(), "head", s.head())
        s.mouse((x + 5, y + 5), "1+", "1-"); time.sleep(.7); s.check(s.states()[n:] in ([], ["idle"], ["walk"]), f"empty corner lets clicks through {s.states()[n:]}")
        m = s.rightclick(); s.shot("pet-menu"); s.check(m, "right click opens the menu")
        if m:
            s.mouse((int(m[1]) + 40, int(m[2]) + 49), "1+", "1-"); s.check(s.until(lambda: s.states()[-1] == "sit", 3), f"menu: stay here {s.states()[-3:]}"); time.sleep(1.5)
            n = len(s.states()); s.mouse(s.head(), "1+", "1-"); s.check(s.until(lambda: "pet" in s.states()[n:], 3), f"tap on the head pets it {s.states()[n:]}"); time.sleep(3); s.still()
            floor = s.box()[1]; bx, by = s.body(); s.mouse((bx, by), "1+", *[(bx + 8 * k, by - 25 * k) for k in range(1, 11)]); time.sleep(.4); top = s.box()[1]; s.shot("drag"); s.mouse("1-")
            s.check(s.states()[-2:].count("held") and top < floor - 150, f"drag lifts it ({floor} -> {top})"); s.check(s.until(lambda: abs(s.box()[1] - floor) <= 1, 5), "falls back to the floor")
            time.sleep(1); m = s.rightclick(); s.mouse((300, 300), "1+", "1-"); time.sleep(.4); print("INFO ", s.version, "menu after a click on a Wayland window:", "still open" if s.popup() else "closed"); m = s.popup() or s.rightclick()
            if m: # does it follow a pointer that is over the desktop or a Wayland window?
                s.mouse((int(m[1]) + 40, int(m[2]) + 19), "1+", "1-"); a = s.box()[0]; far = 150 if a > 600 else 1450; s.mouse((far, 300)); time.sleep(7); b = s.box()[0]
                print("INFO ", s.version, f"follow: pet {a} -> {b}, pointer {far}", s.states()[-4:])
        s.js("global.get_window_actors().filter(a => a.meta_window.get_client_type() === 0).forEach(a => a.meta_window.make_fullscreen()), 1"); time.sleep(2.5)
        print("INFO ", s.version, "behind a full-screen Wayland window the pet is", "visible" if s.box() else "hidden"); s.shot("fullscreen"); win.kill(); time.sleep(1.5)
        if s.box() or s.until(s.box, 3):
            m = s.rightclick()
            if m: s.mouse((int(m[1]) + 40, int(m[2]) + 139), "1+", "1-")
            s.check(s.until(lambda: not s.running() and s.off(), 4), "menu: quit switches the pet off")

def inside():
    os.environ.update(HOME=HOME, XDG_RUNTIME_DIR="/tmp/run", XDG_CONFIG_HOME=CONF[:-1], LIBGL_ALWAYS_SOFTWARE="1", SNOUTLING_LOG="1", DBUS_SYSTEM_BUS_ADDRESS="unix:path=/run/dbus/system_bus_socket", NO_AT_BRIDGE="1")
    for d in (CONF, "/run/dbus", EXT): os.makedirs(d, exist_ok=True)
    os.makedirs("/tmp/run", 0o700, exist_ok=True); os.makedirs("/tmp/.X11-unix", exist_ok=True); os.chmod("/tmp/.X11-unix", 0o1777)
    if "DBUS_SESSION_BUS_ADDRESS" not in os.environ:
        sp.run(["dbus-daemon", "--system", "--fork"]); sp.Popen(["python3", "-m", "dbusmock", "--system", "--template", "logind"], stdout=sp.DEVNULL, stderr=sp.DEVNULL); time.sleep(1.5)
        os.execvp("dbus-run-session", ["dbus-run-session", "--", "python3", *sys.argv])
    shutil.copytree("/src/extension", EXT, dirs_exist_ok=True); shutil.copytree("/src/pets", EXT + "/pets"); open(EXT + "/rottie", "w").write(STUB); os.chmod(EXT + "/rottie", 0o755)
    sp.run(["gsettings", "set", "org.gnome.shell", "enabled-extensions", f"['{UUID}']"]); sp.run(["gsettings", "set", "org.gnome.shell", "welcome-dialog-last-shown-version", "999"])
    s = Shell(); s.version = sp.run(["gnome-shell", "--version"], capture_output=True, text=True).stdout.split()[-1]
    for part in (s.start, s.logic, s.real):
        try: part()
        except Exception as e: s.check(False, f"{part.__name__} stopped by {e!r}"); break
    errors = re.findall(r"^.*(?:JS ERROR|rottie@desktop-pet).*$", open("/tmp/shell.log").read(), re.M); errors = [e for e in errors if "login" not in e and "rottie@" in e]
    s.check(not errors, f"no errors logged by the extension {errors[:3]}"); shutil.copy("/tmp/shell.log", "/out/shell.log"); s.p.kill(); return s.fails

if __name__ == "__main__":
    if "--inside" in sys.argv: sys.exit(inside() > 0)
    with cf.ThreadPoolExecutor(3) as ex: out = list(ex.map(outside, sys.argv[1:] or RELEASES))
    print("".join(out)); sys.exit(any("FAIL" in o for o in out))

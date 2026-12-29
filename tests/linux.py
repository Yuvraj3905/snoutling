#!/usr/bin/env python3
"""Drives the real program with a real pointer on a private screen, every pet. Needs xdotool, xwininfo, and Xvfb or Xephyr.
usage: tests/linux.py [PET...]"""
import concurrent.futures as cf, ctypes, os, re, shutil, subprocess as sp, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); EXE = ROOT + "/rottie"
PETS = sorted(f[:-4] for f in os.listdir(ROOT + "/pets") if f.endswith(".pet"))
STATES = "idle walk run sit lie sleep bow paw shake sniff jump spin belly pet held groom cute".split()
SW, SH = 1600, 900
def gags(pet):  # the clips of a two-legged pet, from the last block of its file
    b = open(f"{ROOT}/pets/{pet}.pet", "rb").read(); k = b.rfind(b"GAGS")
    return [b[k + 12 + 48 * i:][:16].split(b"\0")[0].decode() for i in range(int.from_bytes(b[k + 4:k + 8], "little"))] if k > 0 else []

def screen(n, SW=SW, SH=SH):  # -noreset: otherwise it turns programs away for a moment whenever the last one leaves
    if not shutil.which("Xvfb") and not os.environ.get("WATCH"): sys.exit("install xvfb for a hidden screen, or set WATCH=1 to test in Xephyr windows on yours")
    srv = ["Xvfb", f":{n}", "-screen", "0", f"{SW}x{SH}x24", "-noreset"] if not os.environ.get("WATCH") else ["Xephyr", f":{n}", "-screen", f"{SW}x{SH}", "-no-host-grab"]
    x, env = sp.Popen(srv, stdout=sp.DEVNULL, stderr=sp.DEVNULL), dict(os.environ, DISPLAY=f":{n}")
    for _ in range(100):
        if sp.run(["xwininfo", "-root"], env=env, capture_output=True).returncode == 0: return x, env
        time.sleep(.1)
    x.kill(); sys.exit(f"no private screen :{n}")

class Live:
    def __init__(s, n, pet, *size):
        s.pet, s.fails, s.lines, s.kids, s.tmp = pet, 0, [], [], tempfile.mkdtemp()
        s.x, s.env = screen(n, *size); s.env.update(SNOUTLING_LOG="1", XDG_CONFIG_HOME=s.tmp); s.log = open(f"{s.tmp}/none.txt", "w+")
    def sh(s, *a): return sp.run(a, env=s.env, capture_output=True, text=True, timeout=20).stdout
    def until(s, f, t=5):
        end = time.time() + t
        while time.time() < end:
            v = f()
            if v: return v
            time.sleep(.05)
        return f()
    def check(s, ok, what):
        s.lines.append(f"{'PASS' if ok else 'FAIL'}  {s.pet}: {what}" + ("" if ok else f"   [did: {' '.join(s.states()[-8:])}; window {s.box()}; head {s.head()}; {s.sh('xdotool', 'getmouselocation').strip()}]")); s.fails += not ok
    def start(s, *a, stdin=None):
        s.log = open(f"{s.tmp}/{len(s.kids)}.txt", "w+"); p = sp.Popen([EXE, "--pet", s.pet, *a], env=s.env, stderr=s.log, stdout=s.log, stdin=stdin); s.kids.append(p); return p
    def said(s): s.log.flush(); return open(s.log.name).read().splitlines()
    def states(s): return [l[6:] for l in s.said() if l.startswith("state ")]
    def head(s): return next((tuple(map(int, l.split()[1:])) for l in reversed(s.said()) if re.fullmatch(r"head -?\d+ -?\d+", l)), None)
    def box(s):
        o = s.sh("xwininfo", "-name", "Rottie"); g = lambda k: int(re.search(k + r":\s+(-?\d+)", o)[1])
        return (g("upper-left X"), g("upper-left Y"), g("Width"), g("Height"), int(re.search(r"id: (0x\w+)", o)[1], 16)) if "Width" in o else None
    def over(s, x, y): return int(re.search(r"WINDOW=(\d+)", s.sh("xdotool", "mousemove", str(x), str(y), "sleep", ".25", "getmouselocation", "--shell"))[1])
    def mouse(s, *a): s.sh("xdotool", *map(str, a))
    def spot(s):  # a point on the body, well away from the head
        x, y, w, h, i = s.box(); hx, hy = s.head(); px = x + w // 2 + (-1 if hx > x + w / 2 else 1) * w // 14
        return next(((px, py) for py in range(y + int(h * .62), y + h - 4, 8) if s.over(px, py) == i), (px, y + int(h * .7)))
    def reacts(s, do, want, what, t=4):
        n = len(s.states()); do(); s.check(s.until(lambda: any(v in want for v in s.states()[n:]), t), f"{what} (then: {' '.join(s.states()[n:]) or 'nothing'})")
    def menu(s, item):  # opens the menu on the body and picks an entry, counted from 0
        m = s.rightclick()
        if m: s.mouse("mousemove", m[0] + 40, m[1] + int(m[3] * (item + .5) / 9), "sleep", .1, "click", 1)
        return m
    def rightclick(s):  # it may walk away while being aimed at
        for _ in range(6):
            s.mouse("mousemove", *s.spot(), "click", 3, "sleep", .3); m = s.popup()
            if m: return m
            time.sleep(.5)
    def popup(s):
        for l in s.sh("xwininfo", "-root", "-children").splitlines():
            g = re.search(r"0x(\w+).* (\d+)x(\d+)\+-?\d+\+-?\d+\s+\+(-?\d+)\+(-?\d+)", l)
            if g and int(g[1], 16) != s.box()[4] and 100 < int(g[2]) < 400 and 100 < int(g[3]) < 300: return int(g[4]), int(g[5]), int(g[2]), int(g[3])

    def run(s):
        p = s.start("--do", "sit"); s.check(s.until(lambda: s.box() and s.head(), 8), "shows up")
        x, y, w, h, i = s.box(); time.sleep(1); body = s.spot()
        s.check(s.over(x + 4, y + 4) != i, "empty corner lets clicks through"); s.check(s.over(*body) == i, "body catches clicks")
        s.reacts(lambda: s.mouse("mousemove", *s.head(), "click", 1), ["pet"], "tap on the head pets it")
        time.sleep(1); s.reacts(lambda: s.mouse("mousemove", *s.spot(), "click", 1), set(STATES) - {"idle", "pet", "held"} | {"gag"}, "tap on the body starts a trick")
        s.until(lambda: s.states()[-1] in ("idle", "sit", "lie"), 8); s.menu(1); s.check(s.until(lambda: s.states()[-1] == "sit", 3), "menu: stay here"); time.sleep(1); xy = s.spot(); n = len(s.states())
        s.mouse("mousemove", *xy, "click", "--repeat", 2, "--delay", 90, 1); time.sleep(.8); dbl = (s.states()[n:] or ["nothing"])[0]
        s.check(dbl in ("belly", "cute", "bow", "jump", "gag"), f"double tap: {dbl}")
        for _ in range(3):  # it may still be getting up, so grab again after a miss
            s.until(lambda: s.states()[-1] in ("idle", "sit", "lie"), 9); time.sleep(.6); floor = s.box()[1]; xy = s.spot(); s.mouse("mousemove", *xy, "mousedown", 1, "mousemove", xy[0] + 12, xy[1] - 12)
            if s.until(lambda: s.states()[-1] == "held", 1): break
            s.mouse("mouseup", 1)
        [s.mouse("mousemove", xy[0] + 8 * k, xy[1] - 25 * k) for k in range(1, 11)]; s.until(lambda: s.box()[1] < floor - 150, 3); up = s.box()[1]  # a slow machine draws it late
        s.check(s.states()[-1] == "held" and up < floor - 150, f"drag lifts it ({floor} -> {up})")
        s.mouse("mouseup", 1); s.check(s.until(lambda: abs(s.box()[1] - floor) <= 1, 15), "falls back to the floor")
        time.sleep(1); s.check(s.rightclick(), "right click opens the menu")
        s.mouse("mousemove", 5, 5, "click", 1, "sleep", .3); s.check(not s.popup() and p.poll() is None, "click elsewhere closes the menu")
        s.reacts(lambda: s.menu(2), ["sleep"], "menu: go to sleep")
        time.sleep(1.5); s.reacts(lambda: s.mouse("mousemove", *s.spot(), "click", 1), ["idle", "gag"], "tap wakes it up")
        s.menu(0); far = 100 if s.box()[0] > SW / 2 - w / 2 else SW - 100; was = s.box()[0]; s.mouse("mousemove", far, 300)
        s.check(s.until(lambda: abs(s.box()[0] + w / 2 - far) < abs(was + w / 2 - far) - 150, 9), "follows the cursor")
        q = s.start("--do", "walk"); s.until(lambda: p.poll() is not None, 5); s.check(p.poll() == 3 and q.poll() is None, f"a new copy replaces it (exit {p.poll()})")
        s.until(s.head, 20); a = s.box()[0]; s.until(lambda: abs(s.box()[0] - a) > 20, 8); b = s.box()[0]; s.check(abs(b - a) > 20, f"walks ({a} -> {b})")
        q = s.start("--do", "sit"); s.until(s.head, 20); time.sleep(1); s.menu(8); s.until(lambda: q.poll() is not None, 5); s.check(q.poll() == 0, f"menu: quit (exit {q.poll()})")
    def close(s):
        for p in [*s.kids, s.x]:
            if p.poll() is None: p.terminate()
            try: p.wait(5)
            except sp.TimeoutExpired: p.kill()
        shutil.rmtree(s.tmp)

class Desk:
    """A few plain windows and the list a window manager would publish."""
    def __init__(s, env):
        s.x = x = ctypes.CDLL("libX11.so.6"); x.XOpenDisplay.restype = ctypes.c_void_p; x.XDefaultRootWindow.restype = x.XCreateSimpleWindow.restype = x.XInternAtom.restype = ctypes.c_ulong
        s.d = ctypes.c_void_p(x.XOpenDisplay(env["DISPLAY"].encode())); s.root = ctypes.c_ulong(x.XDefaultRootWindow(s.d)); s.wins = []
    def open(s, x, y, w, h): i = s.x.XCreateSimpleWindow(s.d, s.root, x, y, w, h, 0, 0, 0x5577aa); s.x.XMapRaised(s.d, ctypes.c_ulong(i)); s.wins.append(i); s.tell(); return i
    def move(s, i, x, y): s.x.XMoveWindow(s.d, ctypes.c_ulong(i), x, y); s.x.XSync(s.d, 0)
    def close(s, i): s.x.XDestroyWindow(s.d, ctypes.c_ulong(i)); s.wins.remove(i); s.tell()
    def tell(s):
        a = ctypes.c_ulong(s.x.XInternAtom(s.d, b"_NET_CLIENT_LIST_STACKING", 0)); v = (ctypes.c_ulong * max(1, len(s.wins)))(*s.wins)
        s.x.XChangeProperty(s.d, s.root, a, ctypes.c_ulong(33), 32, 0, v, len(s.wins)); s.x.XSync(s.d, 0)

def company(job):  # windows to stand on, and two pets at once
    s = Live(*job)
    try:
        desk = Desk(s.env); low = desk.open(300, 600, 1000, 200); top = desk.open(500, 450, 600, 300); y = lambda: s.box()[1]; does = lambda w: f"does {w}" in s.said()
        p = s.start("--drop"); s.check(s.until(lambda: does("perch"), 9), "a falling pet lands on a window"); time.sleep(.8); a = s.box(); feet = a[1] + a[3]
        s.check(abs(feet - 450) < 60, f"it stands on the upper window (window edge 450, feet about {feet - 20})")
        for k in range(1, 16): desk.move(top, 500 + 6 * k, 450 + 2 * k); time.sleep(.03)
        time.sleep(.5); b = s.box(); s.check(b[1] - a[1] == 30, f"it rides along when the window moves ({a[:2]} -> {b[:2]})")
        n = len(s.said()); desk.close(top); s.check(s.until(lambda: "does fall" in s.said()[n:] and "does perch" in s.said()[n:], 6), "window closes: it falls onto the one below"); time.sleep(.6); c = s.box()
        s.check(abs(c[1] - a[1] - 150) <= 3, f"it stands on the lower window ({a[1]} -> {c[1]})")
        n = len(s.said()); desk.close(low); s.check(s.until(lambda: "does fall" in s.said()[n:] and abs(y() - 512) < 3, 6), f"no window left: down to the floor ({y()})")
        other = next(q for q in PETS if q != s.pet); log = s.log; me, s.pet = s.pet, other; q = s.start("--join", "--do", "sit"); s.pet = me
        s.check(s.until(lambda: "mates 1" in s.said(), 8) and p.poll() is None, "two pets run together and see each other")
        q2 = s.start("--join", "--do", "sit"); s.until(lambda: p.poll() is not None, 6); s.check(p.poll() == 3 and q.poll() is None, f"--join replaces only the same pet (exit {p.poll()})")
        s.start("--do", "sit"); s.until(lambda: q.poll() is not None and q2.poll() is not None, 6); s.check(q.poll() == 3 and q2.poll() == 3, "a plain start replaces them all")
        p = s.start("--feed", "--drop", stdin=sp.PIPE); tell = lambda x: (p.stdin.write(x.encode()), p.stdin.flush())  # as the GNOME extension does on Wayland
        tell("junk\nw 7,500,450,600,300;9,300,600,1000,200;\nc 100 100\nf 0\n"); s.check(s.until(lambda: does("perch"), 9), "feed: lands on a window it is told about"); time.sleep(.8); a = s.box()
        tell("w 7,560,480,600,300;9,300,600,1000,200;\n"); time.sleep(.6); b = s.box(); s.check((b[0] - a[0], b[1] - a[1]) == (60, 30), f"feed: rides along ({a[:2]} -> {b[:2]})")
        seen = lambda: "IsViewable" in s.sh("xwininfo", "-id", str(a[4])); tell("f 1\n"); s.check(s.until(lambda: not seen(), 4), "feed: hides behind a full-screen window"); tell("f 0\n"); s.check(s.until(seen, 4), "feed: comes back")
        n = len(s.said()); tell("w \n" + "x" * 20000 + "\n"); s.check(s.until(lambda: "does fall" in s.said()[n:], 4) and p.poll() is None, "feed: windows gone, and a broken line does no harm")
        s.until(lambda: s.states()[-1] in ("idle", "sit", "lie"), 8); m = s.rightclick(); tell(f"c {m[0] + 40} {m[1] + m[3] + 15}\n" if m else ""); time.sleep(2); s.check(m and s.popup(), "feed: the menu waits for the pointer to come in")
        if m: tell(f"c {m[0] + 40} {m[1] + 20}\n"); time.sleep(1.5); s.check(s.popup(), "feed: the menu stays while the pointer is in it"); tell("c 5 5\n"); s.check(s.until(lambda: not s.popup(), 3), "feed: the menu closes when the pointer leaves")
        p.stdin.close(); time.sleep(.5); s.check(p.poll() is None, "feed: goes on without the extension")
        w = s.box()[2]; s.sh("xprop", "-root", "-f", "RESOURCE_MANAGER", "8s", "-set", "RESOURCE_MANAGER", "Xft.dpi:\t192\n"); q = s.start(); s.until(s.head, 20); time.sleep(.5)
        s.check(abs(s.box()[2] - 2 * w) < 4, f"twice as large on a 200% desktop ({w} -> {s.box()[2]})"); s.sh("xprop", "-root", "-remove", "RESOURCE_MANAGER"); q.kill()
        s.check(os.path.exists(f"{s.tmp}/snoutling-mood-{s.pet}"), "its mood is remembered")
        s.sh("xdotool", "mousemove", "1500", "300"); s.env["SNOUTLING_PRETEND"] = "break"; s.start("--do", "sit"); s.until(s.head, 20); time.sleep(1); s.menu(4); n = len(s.said())
        wiggle = lambda: (s.mouse("mousemove", 200, 300, "sleep", .1, "mousemove", 220, 320), "does take a break" in s.said()[n:])[1]
        s.check(s.until(wiggle, 12), "suggests a break after a while of work"); s.check(s.until(lambda: re.search("state (bow|gag)", " ".join(s.said()[s.said().index("does take a break"):])) and s.box()[0] < 500, 15), f"it comes to the pointer and stretches ({s.box()[0]})")
        s.check(open(f"{s.tmp}/snoutling-mood-{s.pet}").read().split()[3] == "1", "the choice is remembered"); s.menu(4); s.until(lambda: open(f"{s.tmp}/snoutling-mood-{s.pet}").read().split()[3] == "0", 3); n = len(s.said()); s.until(wiggle, 8); s.check(not wiggle(), "switched off, it does not")
        s.env["SNOUTLING_PRETEND"] = "busy"; s.start(); s.check(s.until(lambda: "does pant" in s.said(), 5), "pants when the processor is busy")
        s.env["SNOUTLING_PRETEND"] = "low"; s.start("--do", "sit"); s.check(s.until(lambda: "does battery low" in s.said(), 6), "notices an empty battery"); del s.env["SNOUTLING_PRETEND"]
    except Exception as e: s.check(False, f"stopped by {e!r}")
    finally: s.close()
    print("\n".join(s.lines), flush=True); return s.fails

def remind(job):  # reminders: the window, the bubble, several pets with one list, and files that are damaged or cannot be written
    s = Live(*job); f = f"{s.tmp}/snoutling-reminders"
    def cli(*a): r = sp.run([EXE, "--remind", *a], env=s.env, capture_output=True, text=True, timeout=20); return r.returncode, r.stdout
    def rows(): return [l.split(" ", 4) for l in open(f).read().splitlines()] if os.path.exists(f) else []
    def due(text, every=0): t = int(time.time()); s.n = getattr(s, "n", 0) + 1; open(f, "a").write(f"{s.n} {t - 5} {t - 5} {every} {text}\n")
    def find(name): m = re.search(r'0x(\w+) "%s".* (\d+)x(\d+)\+-?\d+\+-?\d+\s+\+(-?\d+)\+(-?\d+)' % name, s.sh("xwininfo", "-root", "-children")); return m and tuple(map(int, m.groups()[1:]))
    bub = lambda: (lambda b: b and b[2] > -20 and b)(find("Snoutling reminder")); shut = lambda: s.until(lambda: not bub(), 4); did = lambda w: f"does {w}" in s.said()
    def click(part):  # 0: Done, 1: In 10 min
        time.sleep(.7); w, h, x, y = bub(); s.mouse("mousemove", x + w * (1 + 2 * part) // 4, y + h - 14, "sleep", .1, "click", 1)
    try:
        c, o = cli("Call Zo\u00eb at 5 pm"); s.check(c == 0 and "5:00 PM: Call Zo\u00eb" in o and rows()[0][4] == "Call Zo\u00eb", f"remind: added from the command line ({o.strip()})"); s.check(cli("Call mom")[0] == 2 and len(rows()) == 1, "remind: without a time it is refused")
        many = [sp.Popen([EXE, "--remind", f"thing {i} in {i + 60} min"], env=s.env, stdout=sp.DEVNULL) for i in range(40)]; bad = sum(p.wait(20) != 0 for p in many); s.check(not bad and len(rows()) == 41 and len({r[0] for r in rows()}) == 41, f"remind: 40 added at the same moment, none lost ({len(rows())})")
        os.remove(f); p = s.start("--do", "sit"); s.until(s.head, 20); time.sleep(1); s.menu(5); w = s.until(lambda: "reminders" in s.sh("xdotool", "getwindowfocus", "getwindowname"), 8); s.check(w, "remind: the pet's menu opens the window")
        s.sh("xdotool", "type", "--delay", "20", "Tea and cake in 20 min"); s.sh("xdotool", "key", "Return"); s.check(s.until(lambda: rows() and rows()[0][4] == "Tea and cake" and abs(int(rows()[0][1]) - time.time() - 1200) < 60, 4), f"remind: typed and added ({rows()})")
        s.sh("xdotool", "type", "--delay", "20", "Tex"); s.sh("xdotool", "key", "BackSpace"); s.sh("xdotool", "type", "--delay", "20", "st every hour"); s.sh("xdotool", "key", "Return"); s.check(s.until(lambda: len(rows()) == 2 and rows()[1][3:] == ["60", "Test"], 4), f"remind: corrected with Backspace, repeats ({rows()[1:]})")
        s.sh("xdotool", "type", "--delay", "20", "no time here"); s.sh("xdotool", "key", "Return"); time.sleep(.4); s.check(len(rows()) == 2, "remind: the window refuses one without a time"); cli_again = sp.run([EXE, "--remind"], env=s.env, timeout=8).returncode
        s.check(cli_again == 0 and len(re.findall('"Snoutling reminders"', s.sh("xwininfo", "-root", "-children"))) == 1, "remind: only one window at a time"); w = find("Snoutling reminders"); s.mouse("mousemove", w[2] + w[0] - 24, w[3] + 101, "click", 1)
        s.check(s.until(lambda: [r[4] for r in rows()] == ["Test"], 4), f"remind: the cross removes the right one ({rows()})"); s.sh("xdotool", "key", "Escape"); s.check(s.until(lambda: not find("Snoutling reminders"), 4) and p.poll() is None, "remind: Escape closes the window, the pet stays")
        os.remove(f); s.sh("xdotool", "mousemove", "250", "300"); due("Stretch your legs, and then a much longer text that needs a few lines in the bubble"); s.check(s.until(bub, 16) and s.box()[0] < 500, f"remind: comes to the pointer and shows it ({s.box()[0]})"); time.sleep(.5); b, h = bub(), s.head()
        s.check(b[2] >= 0 and b[2] + b[0] <= SW and b[3] >= 0 and b[3] + b[1] <= h[1] and b[2] - 30 <= h[0] <= b[2] + b[0] + 30, f"remind: the bubble is whole and above the head (bubble {b}, head {h})"); s.check(550 < int(rows()[0][1]) - time.time() <= 601, "remind: put off at once, so nothing is lost")
        s.mouse("mousemove", b[2] + 30, b[3] + 12, "click", 1); time.sleep(.5); s.check(bub() and rows(), "remind: a click on the text does nothing"); click(0); s.check(shut() and not rows(), f"remind: Done removes it ({rows()})"); s.check(did("reminder done"), "remind: it is happy about it")
        due("Water", 60); s.until(bub, 16); click(0); shut(); r = rows(); s.check(len(r) == 1 and 3500 < int(r[0][1]) - time.time() < 3600 and r[0][1] == r[0][2], f"remind: a repeated one comes again in an hour ({r})")
        os.remove(f); due("Later"); s.until(bub, 16); click(1); gone = shut(); r = rows(); s.check(gone and did("reminder later") and len(r) == 1 and 590 < int(r[0][1]) - time.time() <= 600, f"remind: In 10 min puts it off ({r})")
        os.remove(f); due("Hold me"); s.until(bub, 16); time.sleep(.6); xy = s.spot(); a = bub(); s.mouse("mousemove", *xy, "mousedown", 1); [s.mouse("mousemove", xy[0] + 30 * k, xy[1] - 12 * k) for k in range(1, 9)]; s.check(s.until(lambda: bub() and bub()[2] > a[2] + 120, 3), f"remind: the bubble moves with a pet that is carried ({a} -> {bub()})"); s.mouse("mouseup", 1)
        time.sleep(1); s.sh("xdotool", "mousemove", "1500", "200"); me, s.pet, first = s.pet, next(q for q in PETS if q != s.pet), s.log; q = s.start("--join", "--do", "sit"); s.until(s.head, 20); s.pet = me
        third = next(x for x in PETS if x not in (me, "yuvraj") and x != next(q for q in PETS if q != me)); s.pet = third; log2 = s.log; q3 = s.start("--join", "--do", "sit"); s.until(s.head, 20); log3 = s.log; s.pet = me; out = lambda l: open(l.name).read()
        was = [out(l).count("has a reminder") for l in (log2, log3)]; s.check(was == [0, 0], f"remind: the others leave it to the pet that has it ({was}, {int(time.time())}, {rows()}, {[[x for x in out(l).splitlines() if 'remind' in x or 'gives' in x] for l in (first, log2, log3)]})"); s.log = first; p2 = s.start("--join", "--do", "sit"); s.until(lambda: p.poll() is not None, 5); new = s.log
        s.check(p.poll() == 3 and s.until(lambda: sum("has a reminder" in out(l) for l in (log2, log3, new)) == 1, 8), "remind: when that pet leaves, exactly one other brings it"); s.until(bub, 16); click(0); shut(); s.check(not rows(), "remind: answered there")
        for i in range(3): due(f"Number {i}")
        s.check(s.until(lambda: len(re.findall('"Snoutling reminder"', s.sh("xwininfo", "-root", "-children"))) == 3, 20), "remind: three at once, one for each pet"); [k.kill() for k in (q, q3, p2)]; s.until(lambda: not bub(), 3); os.remove(f)
        due("Movie"); p = s.start("--feed", "--do", "sit", stdin=sp.PIPE); tell = lambda x: (p.stdin.write(x.encode()), p.stdin.flush()); tell("c 800 300\nf 0\n"); s.until(bub, 16); tell("f 1\n"); s.check(shut() and s.until(lambda: int(rows()[0][1]) <= time.time(), 3), "remind: a full-screen app hides it"); tell("f 0\n"); s.check(s.until(bub, 16), "remind: and it is back afterwards"); p.kill(); s.until(lambda: not bub(), 3)
        os.remove(f); due("Nobody there"); s.env["SNOUTLING_PRETEND"] = "unheard"; p = s.start("--do", "sit"); del s.env["SNOUTLING_PRETEND"]; s.until(bub, 16); s.check(s.until(lambda: did("gives up for now") and not bub(), 20) and 540 < int(rows()[0][1]) - time.time() < 601, "remind: not answered, it goes away and tries again later")
        open(f, "wb").write(b"# groceries: milk\n1 2 3\n\xff\xfe\x01 junk\n"); due("Among junk"); s.until(bub, 16); click(0); shut(); s.check(open(f, "rb").read() == b"# groceries: milk\n1 2 3\n\xff\xfe\x01 junk\n", "remind: other lines in the file are left alone")
        big = os.urandom(300000); open(f, "wb").write(big); time.sleep(4); s.check(cli("Tea in 5 min")[0] == 2 and open(f, "rb").read() == big and p.poll() is None, "remind: a damaged file is neither used nor overwritten"); os.remove(f)
        if os.getuid(): due("Locked"); os.chmod(s.tmp, 0o500); s.check(cli("Tea in 5 min")[0] == 2, "remind: says so when it cannot save"); time.sleep(4); s.check(p.poll() is None and not bub(), "remind: the pet lives on with files it cannot write"); os.chmod(s.tmp, 0o700)
    except Exception as e: s.check(False, f"remind: stopped by {e!r} at line {e.__traceback__.tb_lineno}")
    finally: os.chmod(s.tmp, 0o700); s.close()
    print("\n".join(s.lines), flush=True); return s.fails

def focus(job):  # the focus timer (8 s of work, 15 s of rest here) and sound, with a player that only writes down what it is asked to play
    s = Live(*job); f = f"{s.tmp}/snoutling-reminders"; heard = f"{s.tmp}/heard"; did = lambda w: s.said().count(f"does {w}"); played = lambda: open(heard).read().splitlines() if os.path.exists(heard) else []
    os.mkdir(f"{s.tmp}/bin")
    for n, ok in ("pw-play", 0), ("paplay", 1): open(f"{s.tmp}/bin/{n}", "w").write(f'#!/bin/sh\necho "{n} $1" >> {heard}\n' + ("" if ok else "exit 1\n")); os.chmod(f"{s.tmp}/bin/{n}", 0o755)
    s.env.update(PATH=f"{s.tmp}/bin:" + s.env["PATH"], SNOUTLING_PRETEND="focus"); wav = os.path.join(ROOT, "pets", s.pet + ".wav")
    def bub(): m = re.search(r'"Snoutling reminder".* (\d+)x(\d+)\+-?\d+\+-?\d+\s+\+(-?\d+)\+(-?\d+)', s.sh("xwininfo", "-root", "-children")); return m and int(m[3]) > -20 and tuple(map(int, m.groups()))
    def click(part): time.sleep(.7); w, h, x, y = bub(); s.mouse("mousemove", x + w * (1 + 2 * part) // 4, y + h - 14, "sleep", .1, "click", 1); s.check(s.until(lambda: not bub(), 4), "focus: the bubble closes")
    try:
        p = s.start("--do", "sit"); s.until(s.head, 20); time.sleep(1); s.menu(6); s.check(s.until(lambda: did("focus") == 1, 3), "focus: starts from the menu"); s.check(s.until(lambda: s.states()[-1] == "sleep", 4), f"focus: it naps meanwhile {s.states()[-3:]}")
        s.check(s.until(lambda: did("work is over"), 12) and s.until(bub, 14), "focus: tells when the time is up"); s.check(not played(), "sound: silent unless asked for")
        s.menu(7); s.check(s.until(lambda: len(played()) >= 2, 4) and played()[:2] == [f"pw-play {wav}", f"paplay {wav}"], f"sound: heard when switched on, tries the next player ({played()})")  # the bubble waits, so there is time for the menu
        click(0); s.check(did("rest") == 1, "focus: Take 5 min starts the break"); time.sleep(3); s.check(not bub() and s.states()[-1] != "sleep" or did("rest is over"), "focus: it is awake in the break")
        s.check(s.until(lambda: did("rest is over"), 25) and s.until(bub, 14), "focus: tells when the break is over"); s.check(s.until(lambda: len(played()) >= 4, 3), f"sound: with the bubble ({len(played())}, {[x[5:] for x in s.said() if x[:4] == 'does']})"); n = len(played()); time.sleep(2); s.check(len(played()) == n, "sound: once, not over and over")
        click(0); s.check(did("focus") == 2, "focus: Start begins another round"); open(f, "w").write(f"5 {int(time.time()) - 5} 9 0 In between\n"); s.check(s.until(lambda: did("has a reminder"), 6) and s.until(bub, 14), "focus: a reminder still comes through"); click(0); s.check(not open(f).read(), "focus: and is answered as usual")
        s.check(s.until(lambda: did("work is over") == 2, 14) and s.until(bub, 14), "focus: the round ends after it"); click(1); s.check(did("focus over") == 1, "focus: Stop ends it"); time.sleep(7); s.check(not bub() and did("work is over") + did("rest is over") == 3, "focus: and it stays off")
        s.menu(6); s.until(lambda: did("focus") == 3, 3); time.sleep(1); s.menu(6); s.check(s.until(lambda: did("focus over") == 2, 3), "focus: the menu stops it"); time.sleep(8); s.check(did("work is over") == 2, "focus: stopped for good")
        s.menu(8); s.check(s.until(lambda: p.poll() == 0, 5), "focus: quits"); n = len(played()); open(f, "w").write(f"6 {int(time.time()) - 5} 9 0 Loud\n"); p = s.start("--do", "sit"); s.check(s.until(bub, 16) and s.until(lambda: len(played()) == n + 2, 3), "sound: is remembered, reminders have it too"); click(0); s.until(s.head, 20); s.menu(7); n = len(played()); time.sleep(1); open(f, "w").write(f"7 {int(time.time()) - 5} 9 0 Quiet\n"); s.until(bub, 16); time.sleep(1); s.check(len(played()) == n, "sound: off again"); click(0)
        s.check(s.sh("ps", "-o", "stat=", "--ppid", str(p.pid)).strip() == "", "sound: leaves no dead processes behind")
    except Exception as e: s.check(False, f"focus: stopped by {e!r} at line {e.__traceback__.tb_lineno}")
    finally: s.close()
    print("\n".join(s.lines), flush=True); return s.fails

def screens(job):  # two screens side by side: a monitor and a taller laptop screen; the monitor is unplugged and comes back
    s = Live(*job, 3840, 1200); f = f"{s.tmp}/snoutling-reminders"; monitor = lambda on: s.sh("xprop", "-root", "-f", "_GTK_WORKAREAS_D0", "32c", "-set", "_GTK_WORKAREAS_D0", ("0, 0, 1920, 1080, " if on else "") + "1920, 0, 1920, 1200")  # as GNOME tells it
    monitor(1); mid = lambda: s.box()[0] + s.box()[2] // 2; feet = lambda: s.box()[1] + s.box()[3] - 16
    def inside(r, what):  # wholly on one of the two
        ok = r and any(r[0] >= x and r[0] + r[2] <= x + w and r[1] >= 0 and r[1] + r[3] <= h for x, w, h in ((0, 1920, 1080), (1920, 1920, 1200))); s.check(ok, f"screens: {what} is whole on one screen ({r})")
    def bub(): m = re.search(r'"Snoutling reminder".* (\d+)x(\d+)\+-?\d+\+-?\d+\s+\+(-?\d+)\+(-?\d+)', s.sh("xwininfo", "-root", "-children")); return m and int(m[3]) > -20 and (int(m[3]), int(m[4]), int(m[1]), int(m[2]))
    def drag(to): x, y = s.spot(); s.mouse("mousemove", x, y, "mousedown", 1); [s.mouse("mousemove", x + (to - x) * k // 12, y - 25 * min(k, 6)) for k in range(1, 13)]; time.sleep(.5); s.mouse("mouseup", 1)
    try:
        s.sh("xdotool", "mousemove", "300", "300"); p = s.start("--do", "sit"); s.until(s.head, 20); time.sleep(1); s.menu(0)
        for to, floor, name in ((3500, 1200, "to the laptop"), (400, 1080, "to the monitor"), (3000, 1200, "and back")):
            s.sh("xdotool", "mousemove", str(to), "300"); s.check(s.until(lambda: abs(mid() - to) < 330, 45), f"screens: follows {name} ({mid()}, pointer {to})"); time.sleep(1); s.check(s.until(lambda: abs(feet() - floor) <= 8, 5), f"screens: stands on the floor there ({feet()} of {floor})")
        s.sh("xdotool", "mousemove", "1700", "300"); s.until(lambda: abs(mid() - 1700) < 330, 45); time.sleep(1); s.menu(1); time.sleep(1); drag(1880); s.until(lambda: abs(feet() - 1080) <= 8 or abs(feet() - 1200) <= 8, 8); time.sleep(1); inside(s.rightclick(), "the menu at the border"); s.sh("xdotool", "mousemove", "300", "100"); time.sleep(3)
        open(f, "w").write(f"5 {int(time.time()) - 5} 9 0 A reminder told right where the two screens meet, long enough for two lines\n"); s.until(bub, 16); time.sleep(1); inside(bub(), "the bubble at the border")
        x, y, w, h = bub(); s.mouse("mousemove", x + w // 4, y + h - 14, "sleep", .1, "click", 1); s.check(s.until(lambda: not bub(), 4), "screens: and can be answered"); drag(900); s.check(s.until(lambda: mid() < 1700 and abs(feet() - 1080) <= 8, 10), f"screens: carried to the monitor ({mid()}, {feet()})")
        monitor(0); s.check(s.until(lambda: mid() >= 1920 and abs(feet() - 1200) <= 8, 12), f"screens: the monitor is unplugged, it comes to the laptop ({mid()}, {feet()})"); s.check(p.poll() is None, "screens: and lives on"); monitor(1); time.sleep(2); s.menu(1); s.menu(0); s.sh("xdotool", "mousemove", "500", "300"); s.check(s.until(lambda: abs(mid() - 500) < 330, 45), f"screens: plugged in again, it can go there ({mid()})")
    except Exception as e: s.check(False, f"screens: stopped by {e!r} at line {e.__traceback__.tb_lineno}")
    finally: s.close()
    print("\n".join(s.lines), flush=True); return s.fails

def live(job):
    s = Live(*job)
    try: s.run()
    except Exception as e: s.check(False, f"stopped by {e!r}")
    finally: s.close()
    print("\n".join(s.lines), flush=True); return s.fails

def look(job, env):  # every activity must be drawn whole: not empty, not cut off at the window edge
    pet, st = job; bad = []
    with tempfile.TemporaryDirectory() as t:
        for at in ("0.4", "1.2", "3"):
            r = sp.run([EXE, "--pet", pet, "--do", st, "--at", at, "--shot", t + "/a.ppm"], capture_output=True, text=True, timeout=60, env=env)
            if r.returncode: return [f"{pet} {st} {at}s: exit {r.returncode} {r.stderr[-200:]}"]
            head, px = open(t + "/a.ppm", "rb").read().split(b"\n", 1); w, h = map(int, head.split()[1:3]); bg = px[:3]
            rows = [px[y * w * 3:(y + 1) * w * 3] for y in range(h)]
            drawn = sum(row[x * 3:x * 3 + 3] != bg for row in rows[::4] for x in range(0, w, 4)) / (w * h / 16)
            side = lambda x: sum(max(abs(row[x * 3 + k] - bg[k]) for k in range(3)) > 60 for row in rows)
            cut = {"top": rows[0] != bg * w, "left": side(0) > 0, "right": side(w - 1) > 0}
            if not .04 < drawn < .6: bad.append(f"{pet} {st} {at}s: covers {drawn:.0%} of the window")
            bad += [f"{pet} {st} {at}s: cut off at the {k}" for k, v in cut.items() if v]
    return bad

if __name__ == "__main__":
    pets = sys.argv[1:] or PETS; many = max(2, min(4, (os.cpu_count() or 2) // 2))
    x, env = screen(89)
    with cf.ThreadPoolExecutor(many) as ex:
        bad = [b for r in ex.map(lambda j: look(j, env), [(p, s) for p in pets for s in dict.fromkeys(STATES + gags(p)) if s not in ("held", "groom", "cute", "fall")]) for b in r]
        print("\n".join("FAIL  " + b for b in bad) or f"PASS  {len(pets)} pets drawn whole in every activity", flush=True); x.terminate(); x.wait()
        both = [ex.submit(live, (90 + i, p)) for i, p in enumerate(pets)] + [ex.submit(company, (110 + i, p)) for i, p in enumerate(pets[:3])] + [ex.submit(remind, (120 + i, p)) for i, p in enumerate([p for p in ("rottweiler", "grumbo") if p in pets] or pets[:1])] + [ex.submit(focus, (125 + i, p)) for i, p in enumerate([p for p in ("maine-coon", "vesper") if p in pets] or pets[:1])] + [ex.submit(screens, (128, pets[0]))]
        fails = len(bad) + sum(f.result() for f in both)
    sys.exit(fails > 0)

#!/usr/bin/env python3
"""Drives the real program with a real pointer on a private screen, every pet. Needs xdotool, xwininfo, and Xvfb or Xephyr.
usage: tests/linux.py [PET...]"""
import concurrent.futures as cf, os, re, shutil, subprocess as sp, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); EXE = ROOT + "/rottie"
STATES = "idle walk run sit lie sleep bow paw shake sniff jump spin belly pet held groom cute".split()
SW, SH = 1600, 900
def gags(pet):  # the clips of a two-legged pet, from the last block of its file
    b = open(f"{ROOT}/pets/{pet}.pet", "rb").read(); k = b.rfind(b"GAGS")
    return [b[k + 12 + 48 * i:][:16].split(b"\0")[0].decode() for i in range(int.from_bytes(b[k + 4:k + 8], "little"))] if k > 0 else []

def screen(n):
    srv = ["Xvfb", f":{n}", "-screen", "0", f"{SW}x{SH}x24"] if shutil.which("Xvfb") else ["Xephyr", f":{n}", "-screen", f"{SW}x{SH}", "-no-host-grab"]
    x, env = sp.Popen(srv, stdout=sp.DEVNULL, stderr=sp.DEVNULL), dict(os.environ, DISPLAY=f":{n}")
    for _ in range(100):
        if sp.run(["xwininfo", "-root"], env=env, capture_output=True).returncode == 0: return x, env
        time.sleep(.1)
    x.kill(); sys.exit(f"no private screen :{n}")

class Live:
    def __init__(s, n, pet):
        s.pet, s.fails, s.lines, s.kids, s.tmp = pet, 0, [], [], tempfile.mkdtemp()
        s.x, s.env = screen(n); s.env["SNOUTLING_LOG"] = "1"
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
    def start(s, *a):
        s.log = open(f"{s.tmp}/{len(s.kids)}.txt", "w+"); p = sp.Popen([EXE, "--pet", s.pet, *a], env=s.env, stderr=s.log, stdout=s.log); s.kids.append(p); return p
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
        if m: s.mouse("mousemove", m[0] + 40, m[1] + int(m[3] * (item + .5) / 5), "sleep", .1, "click", 1)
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
        s.until(lambda: s.states()[-1] in ("idle", "sit", "lie"), 8); xy = s.spot(); n = len(s.states())
        s.mouse("mousemove", *xy, "click", "--repeat", 2, "--delay", 90, 1); time.sleep(.8); dbl = (s.states()[n:] or ["nothing"])[0]
        s.check(dbl in ("belly", "cute", "bow", "jump", "gag"), f"double tap: {dbl}")
        s.until(lambda: s.states()[-1] in ("idle", "sit", "lie"), 9); s.menu(1); s.check(s.until(lambda: s.states()[-1] == "sit", 3), "menu: stay here"); time.sleep(1); floor = s.box()[1]; xy = s.spot()
        s.mouse("mousemove", *xy, "mousedown", 1); [s.mouse("mousemove", xy[0] + 8 * k, xy[1] - 25 * k) for k in range(1, 11)]; time.sleep(.3); up = s.box()[1]
        s.check(s.states()[-1] == "held" and up < floor - 150, f"drag lifts it ({floor} -> {up})")
        s.mouse("mouseup", 1); s.check(s.until(lambda: abs(s.box()[1] - floor) <= 1, 5), "falls back to the floor")
        time.sleep(1); s.check(s.rightclick(), "right click opens the menu")
        s.mouse("mousemove", 5, 5, "click", 1, "sleep", .3); s.check(not s.popup() and p.poll() is None, "click elsewhere closes the menu")
        s.reacts(lambda: s.menu(2), ["sleep"], "menu: go to sleep")
        time.sleep(1.5); s.reacts(lambda: s.mouse("mousemove", *s.spot(), "click", 1), ["idle", "gag"], "tap wakes it up")
        s.menu(0); far = 100 if s.box()[0] > SW / 2 - w / 2 else SW - 100; was = s.box()[0]; s.mouse("mousemove", far, 300)
        s.check(s.until(lambda: abs(s.box()[0] + w / 2 - far) < abs(was + w / 2 - far) - 150, 9), "follows the cursor")
        q = s.start("--do", "walk"); s.until(lambda: p.poll() is not None, 5); s.check(p.poll() == 3 and q.poll() is None, f"a new copy replaces it (exit {p.poll()})")
        s.until(s.head, 5); a = s.box()[0]; s.until(lambda: abs(s.box()[0] - a) > 20); s.check(abs(s.box()[0] - a) > 20, f"walks ({a} -> {s.box()[0]})")
        q = s.start("--do", "sit"); s.until(s.head, 5); time.sleep(1); s.menu(4); s.until(lambda: q.poll() is not None, 5); s.check(q.poll() == 0, f"menu: quit (exit {q.poll()})")
    def close(s):
        for p in [*s.kids, s.x]:
            if p.poll() is None: p.terminate()
            try: p.wait(5)
            except sp.TimeoutExpired: p.kill()
        shutil.rmtree(s.tmp)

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
    pets = sys.argv[1:] or sorted(f[:-4] for f in os.listdir(ROOT + "/pets") if f.endswith(".pet")); many = max(2, min(4, (os.cpu_count() or 2) // 2))
    x, env = screen(89)
    with cf.ThreadPoolExecutor(many) as ex:
        bad = [b for r in ex.map(lambda j: look(j, env), [(p, s) for p in pets for s in dict.fromkeys(STATES + gags(p)) if s not in ("held", "groom", "cute", "fall")]) for b in r]
        print("\n".join("FAIL  " + b for b in bad) or f"PASS  {len(pets)} pets drawn whole in every activity", flush=True); x.terminate(); x.wait()
        fails = len(bad) + sum(ex.map(live, [(90 + i, p) for i, p in enumerate(pets)]))
    sys.exit(fails > 0)

#!/usr/bin/env python3
"""
سبورة التكتيك (Tactics Board) · زاهي ستوديو
فيديو موشن لهجمة أو خطة كرة قدم: ملعب من فوق، والكاميرا تلحق الكورة، والأسهم تترسم مع كل تمريرة وجري وتسديدة.

الأوامر:
  python3 tactics.py build  <play.json> <work>
  python3 tactics.py stills <work> <t1> [t2 ...]
  python3 tactics.py render <work> <out.mp4> [--audio voice.wav] [--jobs 3]
  python3 tactics.py all    <play.json> <work> <out.mp4> [--audio voice.wav]

الإحداثيات بالمتر: x من ٠ (مرمانا) إلى ١٠٥ (مرمى الخصم)، و y من ٠ (يسار المهاجم) إلى ٦٨ (يمينه).
"""
import json, math, os, shutil, subprocess, sys, pathlib

HERE = pathlib.Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
SIZES = {"9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350), "16:9": (1920, 1080)}
L_, W_ = 105.0, 68.0

THEMES = {
    "grass": dict(bg="#1d5a2c", grassA="#2f7d3b", grassB="#2a7336", line="rgba(255,255,255,.88)", accent="#f5b301",
                  pass_="#ffffff", capBg="#0d0f14", capFg="#ffffff", labelBg="rgba(10,12,18,.78)", labelFg="#ffffff"),
    "board": dict(bg="#0b1220", grassA="#13213a", grassB="#111d33", line="rgba(226,232,240,.55)", accent="#f5b301",
                  pass_="#e2e8f0", capBg="#f8fafc", capFg="#0b1220", labelBg="rgba(248,250,252,.92)", labelFg="#0b1220"),
    "chalk": dict(bg="#183a2a", grassA="#1f4a35", grassB="#1d4532", line="rgba(255,255,255,.75)", accent="#fde047",
                  pass_="#ffffff", capBg="#fef9c3", capFg="#14281d", labelBg="rgba(255,255,255,.9)", labelFg="#14281d"),
}
TEAM_DEFAULTS = {
    "home": dict(color="#f5c518", edge="#1e3a8a", text="#1e3a8a", run="#fde68a"),
    "away": dict(color="#1d4ed8", edge="#ffffff", text="#ffffff", run="#93c5fd"),
}


def dist(a, b): return math.hypot(b[0] - a[0], b[1] - a[1])


def build(play_path, work):
    play_path = pathlib.Path(play_path).resolve()
    cfg = json.load(open(play_path, encoding="utf-8"))
    work = pathlib.Path(work).resolve(); work.mkdir(parents=True, exist_ok=True)
    W, H = SIZES.get(cfg.get("size", "9:16"), SIZES["9:16"])
    S = min(W, H) / 1080; asp = W / H
    portrait = H > W * 1.1
    theme = {**THEMES.get(cfg.get("theme", "grass"), THEMES["grass"]), **cfg.get("colors", {})}
    speed = float(cfg.get("speed", 1.0))

    # x,y (pitch metres) -> u,v (screen-oriented metres). Portrait: attack upward.
    def M(p):
        x, y = p
        return (y, L_ - x) if portrait else (x, y)

    def Md(d):  # direction vector
        dx, dy = d
        return (dy, -dx) if portrait else (dx, dy)

    # ---------------- pitch geometry
    def poly(pts): return "M" + "L".join(f"{u:.2f},{v:.2f}" for u, v in (M(p) for p in pts))

    def arc(cx, cy, r, a0, a1, n=48):
        return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]

    lines = [poly([(0, 0), (L_, 0), (L_, W_), (0, W_), (0, 0)]), poly([(52.5, 0), (52.5, W_)]),
             poly(arc(52.5, 34, 9.15, 0, 360, 72))]
    for x0, x1 in ((0, 16.5), (L_, L_ - 16.5)):
        lines.append(poly([(x0, 13.84), (x1, 13.84), (x1, 54.16), (x0, 54.16)]))
    for x0, x1 in ((0, 5.5), (L_, L_ - 5.5)):
        lines.append(poly([(x0, 24.84), (x1, 24.84), (x1, 43.16), (x0, 43.16)]))
    a = math.degrees(math.acos(5.5 / 9.15))
    lines.append(poly(arc(11, 34, 9.15, -a, a)))
    lines.append(poly(arc(94, 34, 9.15, 180 - a, 180 + a)))
    for cx, cy, a0 in ((0, 0, 0), (L_, 0, 90), (L_, W_, 180), (0, W_, 270)):
        lines.append(poly(arc(cx, cy, 1, a0, a0 + 90, 8)))
    for gx, d in ((0, -2.2), (L_, 2.2)):   # goals with a simple net
        lines.append(poly([(gx, 30.34), (gx + d, 30.34), (gx + d, 37.66), (gx, 37.66)]))
        for i in range(1, 5):
            yy = 30.34 + 7.32 * i / 5; lines.append(poly([(gx, yy), (gx + d, yy)]))
    fills = []
    for sx, sy, r in ((52.5, 34, .35), (11, 34, .3), (94, 34, .3)):
        fills.append(poly(arc(sx, sy, r, 0, 360, 16)) + "Z")
    stripes = []
    m = 9.0
    u0, v0 = M((-m, -m)); u1, v1 = M((L_ + m, W_ + m))
    stripes.append([min(u0, u1), min(v0, v1), abs(u1 - u0), abs(v1 - v0), theme["bg"]])
    for i in range(12):
        xa, xb = L_ * i / 12, L_ * (i + 1) / 12
        ua, va = M((xa, 0)); ub, vb = M((xb, W_))
        stripes.append([min(ua, ub), min(va, vb), abs(ub - ua), abs(vb - va), theme["grassA"] if i % 2 == 0 else theme["grassB"]])

    # ---------------- players
    teams = {k: {**TEAM_DEFAULTS.get(k, TEAM_DEFAULTS["home"]), **v} for k, v in cfg.get("teams", {}).items()}
    for k in ("home", "away"): teams.setdefault(k, dict(TEAM_DEFAULTS[k]))
    players_out, tracks, pos = [], {}, {}
    for p in cfg["players"]:
        tm = teams[p.get("team", "home")]
        players_out.append(dict(id=p["id"], name=p.get("name", ""), num=p.get("num", ""), color=tm["color"], edge=tm["edge"], text=tm["text"]))
        pos[p["id"]] = tuple(p["pos"])
        u, v = M(p["pos"]); tracks[p["id"]] = [[0.0, u, v, "e"]]
    team_of = {p["id"]: p.get("team", "home") for p in cfg["players"]}

    def move(pid, path_xy, t0, t1):
        """append keyframes for a run along path (pitch metres)"""
        pts = [pos[pid]] + [tuple(q) for q in path_xy]
        u, v = M(pos[pid])
        if tracks[pid][-1][0] < t0 - 1e-6: tracks[pid].append([t0, u, v, "e"])
        total = sum(dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)) or 1
        acc = 0
        for i in range(1, len(pts)):
            acc += dist(pts[i - 1], pts[i])
            uu, vv = M(pts[i]); tracks[pid].append([t0 + (t1 - t0) * acc / total, uu, vv, "lin" if len(pts) > 2 else "e"])
        pos[pid] = pts[-1]
        return pts

    holder = cfg.get("ball")
    ball_free = None
    if isinstance(holder, list): ball_free, holder = tuple(holder), None
    off_d = Md((1.15, 0.35))
    ball, arrows, caps, focus, goals, cams = [], [], [], [], [], []
    t = float(cfg.get("intro", 1.8))
    hold_since = 0.0

    def ball_pos():
        if holder:
            return (pos[holder][0] + 1.15, pos[holder][1] + .35)
        return ball_free

    def close_hold(t_end):
        nonlocal hold_since
        if holder and t_end > hold_since:
            ball.append(dict(t0=hold_since, t1=t_end, holder=holder, off=list(off_d)))

    def fit(points_xy, zoom=1.0, lead=None):
        uv = [M(p) for p in points_xy]
        us = [p[0] for p in uv]; vs = [p[1] for p in uv]
        du, dv = max(us) - min(us), max(vs) - min(vs)
        w = max(du + 16, (dv + 16) * asp, float(cfg.get("min_view", 30 if portrait else 42))) * zoom
        cu, cv = (max(us) + min(us)) / 2, (max(vs) + min(vs)) / 2
        return dict(u=cu, v=cv, w=w)

    gu, gv = M((L_ / 2, W_ / 2))
    full = dict(u=gu, v=gv, w=max((W_ + 8) if portrait else (L_ + 12), ((L_ + 14) if portrait else (W_ + 10)) * asp))
    if cfg.get("title") or cfg.get("outro_title"):   # leave room for the title above the pitch
        full["v"] -= ((13.0 if (cfg.get("subtitle") or cfg.get("outro_sub")) else 9.0) if portrait else 0.0)
        if not portrait: full["w"] *= 1.12; full["v"] -= 4.0
    cams.append(dict(t=0.0, **dict(full, w=full["w"] * 1.05)))
    cams.append(dict(t=max(0.0, t - 0.6), **full))

    for ev in cfg["events"]:
        typ = ev["type"]
        if "t" in ev: t = max(t, float(ev["t"]))
        t0 = t
        involved, fpl = [], []
        also = ev.get("also", [])
        if typ == "pass":
            src = ev.get("from", holder)
            A = ball_pos() if src == holder else (pos[src][0] + 1.15, pos[src][1] + .35)
            rcv = ev["to"]
            B = tuple(ev.get("to_pos", pos[rcv]))
            air = bool(ev.get("air", False))
            d = dist(A, B)
            dur = float(ev.get("dur", (0.9 + d / 24) if air else (0.55 + d / 26))) / speed
            close_hold(t0)
            # receiver runs onto the ball if the pass goes to space
            if dist(pos[rcv], B) > 1.5:
                start = pos[rcv]
                rpts = move(rcv, [(B[0] - 1.15, B[1] - .35)], t0, t0 + dur)
                arrows.append(dict(pts=[list(M(p)) for p in rpts], t0=t0, t1=t0 + dur, color=teams[team_of[rcv]]["run"], w=5, dash=False, keep=True))
                involved += [start]
            nu = M(A); nv = M(B)
            if air:
                mid = ((A[0] + B[0]) / 2, (A[1] + B[1]) / 2)
                nrm = (-(B[1] - A[1]), B[0] - A[0]); ln = math.hypot(*nrm) or 1
                c = (mid[0] + nrm[0] / ln * d * .12, mid[1] + nrm[1] / ln * d * .12)
                pts = [M(((1 - s) ** 2 * A[0] + 2 * (1 - s) * s * c[0] + s * s * B[0], (1 - s) ** 2 * A[1] + 2 * (1 - s) * s * c[1] + s * s * B[1])) for s in (i / 24 for i in range(25))]
            else:
                pts = [nu, nv]
            ball.append(dict(t0=t0, t1=t0 + dur, pts=[list(p) for p in pts], h=min(9.0, d * .22) if air else 0.0, kind="pass"))
            arrows.append(dict(pts=[list(p) for p in pts], t0=t0, t1=t0 + dur, color=theme["pass_"], w=4, dash=True, keep=True, ease="lin"))
            holder, hold_since = rcv, t0 + dur
            involved += [A, B]; fpl = [src, rcv]
        elif typ in ("run", "dribble"):
            pid = ev.get("player", holder)
            path = ev.get("path") or [ev["to"]]
            start = pos[pid]
            d = sum(dist(p, q) for p, q in zip([start] + [tuple(x) for x in path[:-1]], [tuple(x) for x in path]))
            dur = float(ev.get("dur", 0.45 + d / 6.5)) / speed
            if pid == holder:
                close_hold(t0); hold_since = t0
            rpts = move(pid, path, t0, t0 + dur)
            col = teams[team_of[pid]]["run"]
            arrows.append(dict(pts=[list(M(p)) for p in rpts], t0=t0, t1=t0 + dur, color=col, w=5, dash=False, keep=True))
            involved += rpts; fpl = [pid]
        elif typ == "shot":
            pid = ev.get("player", holder)
            A = ball_pos()
            tgt = tuple(ev.get("target", [L_, 34]))
            res = ev.get("result", "goal")
            end = (L_ + 1.4, tgt[1]) if res == "goal" else tgt
            d = dist(A, end)
            dur = float(ev.get("dur", 0.45 + d / 45)) / speed
            close_hold(t0)
            pts = [list(M(A)), list(M(end))]
            ball.append(dict(t0=t0, t1=t0 + dur, pts=pts, h=float(ev.get("height", 1.2)), kind="shot"))
            arrows.append(dict(pts=pts, t0=t0, t1=t0 + dur, color=theme["accent"], w=8, dash=False, keep=True, ease="out"))
            holder, ball_free = None, end
            involved += [A, end]; fpl = [pid]
            if res == "goal":
                goals.append(t0 + dur)
                dur += float(ev.get("celebrate", 1.9))
        elif typ == "move":
            dur = float(ev.get("dur", 1.4)) / speed
            for mv in ev.get("moves", []):
                pid = mv["player"]; start = pos[pid]
                rpts = move(pid, mv.get("path") or [mv["to"]], t0, t0 + dur)
                if mv.get("arrow", True):
                    arrows.append(dict(pts=[list(M(p)) for p in rpts], t0=t0, t1=t0 + dur, color=teams[team_of[pid]]["run"], w=4, dash=False, keep=False))
                involved += rpts
            if holder:
                close_hold(t0); hold_since = t0
        else:  # hold
            dur = float(ev.get("dur", 1.2)) / speed
            involved += [pos[p] for p in ev.get("focus", [])] or ([ball_pos()] if ball_pos() else [])
            fpl = ev.get("focus", [])
        # simultaneous movements of other players
        for mv in also:
            pid = mv["player"]; start = pos[pid]
            if pid == holder:
                close_hold(t0); hold_since = t0
            rpts = move(pid, mv.get("path") or [mv["to"]], t0, t0 + dur)
            if mv.get("arrow", True):
                arrows.append(dict(pts=[list(M(p)) for p in rpts], t0=t0, t1=t0 + dur, color=teams[team_of[pid]]["run"], w=4, dash=False, keep=bool(mv.get("keep", False))))
            if mv.get("in_view", True): involved += rpts
        if ev.get("focus"): fpl = ev["focus"]
        for f in fpl: focus.append(dict(id=f, t0=t0, t1=t0 + dur))
        if ev.get("caption"): caps.append(dict(t0=t0 + .1, t1=t0 + dur + float(ev.get("linger", .5)), text=ev["caption"]))
        if involved:
            cf = fit(involved, float(ev.get("zoom", 1.0)))
            cams.append(dict(t=t0 + min(.35, dur * .3), **cf))
            cams.append(dict(t=t0 + dur, **dict(cf, w=cf["w"] * .97)))
        t = t0 + dur

    close_hold(t + 10)
    # free captions and highlights (for syncing with a voice-over)
    for c in cfg.get("captions", []):
        caps.append(dict(t0=float(c["t"]), t1=float(c.get("until", float(c["t"]) + 2.0)), text=c["text"]))
    for h in cfg.get("highlights", []):
        focus.append(dict(id=h["player"], t0=float(h["t"]), t1=float(h.get("until", float(h["t"]) + 2.0))))
    # overlapping captions: cut the earlier one when the next starts
    caps.sort(key=lambda c: c["t0"])
    for a_, b_ in zip(caps, caps[1:]):
        a_["t1"] = min(a_["t1"], b_["t0"])
    t_out = t
    out_dur = float(cfg.get("outro", 3.0))
    cams.append(dict(t=t_out + 1.3, **full))
    total = float(cfg.get("until", t_out + out_dur))
    cams.append(dict(t=total, **dict(full, w=full["w"] * .97)))
    cams.sort(key=lambda c: c["t"])

    Lay = dict(title=(190 if portrait else 50) * S, cap=(H - 520 * S) if portrait else H - 150 * S,
               score=(130 if portrait else 30) * S if not cfg.get("title") else (H - 640 * S if portrait else H - 230 * S))
    D = dict(W=W, H=H, S=S, colors=theme, pitch=dict(stripes=stripes, lines=lines, fills=fills),
             players=players_out, tracks=tracks, ball=ball, arrows=arrows, caps=caps, focus=focus, goals=goals,
             cam=cams, kFull=W / full["w"], T=dict(intro=float(cfg.get("intro", 1.8)), outro=t_out),
             title=cfg.get("title", ""), subtitle=cfg.get("subtitle", ""), outroTitle=cfg.get("outro_title", ""),
             outroSub=cfg.get("outro_sub", ""), score=cfg.get("score", ""), goalText=cfg.get("goal_text", "هدف!"),
             L=Lay, fps=int(cfg.get("fps", 30)))
    html = (ASSETS / "template.html").read_text(encoding="utf-8").replace("/*DATA*/null", json.dumps(D, ensure_ascii=False))
    (work / "scene.html").write_text(html, encoding="utf-8")
    if (work / "fonts").exists(): shutil.rmtree(work / "fonts")
    shutil.copytree(ASSETS / "fonts", work / "fonts")
    json.dump(dict(W=W, H=H, fps=D["fps"], total=total), open(work / "meta.json", "w"))
    evs = []
    tt = float(cfg.get("intro", 1.8))
    print(f"✅ scene.html · {total:.1f}s · goals at " + ", ".join(f"{g:.1f}s" for g in goals) + f" · replay from {t_out:.1f}s")
    for c in caps: print(f"   {c['t0']:.1f}–{c['t1']:.1f}s  {c['text']}")
    return work


# ---------------------------------------------------------------- render (same engine as the other Zahi motion skills)
def ensure_playwright():
    try:
        import playwright  # noqa
        return True
    except ImportError:
        for extra in ([], ["--break-system-packages"]):
            if subprocess.run([sys.executable, "-m", "pip", "install", "-q", *extra, "playwright"], capture_output=True).returncode == 0:
                return True
        return False


def launch(p):
    for exe in ["/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"]:
        if os.path.exists(exe):
            return p.chromium.launch(executable_path=exe, args=["--no-sandbox"])
    try:
        return p.chromium.launch(args=["--no-sandbox"])
    except Exception:
        subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], capture_output=True)
        return p.chromium.launch(args=["--no-sandbox"])


def ffmpeg_bin():
    f = shutil.which("ffmpeg")
    if f: return f
    try:
        import imageio_ffmpeg
    except ImportError:
        for extra in ([], ["--break-system-packages"]):
            if subprocess.run([sys.executable, "-m", "pip", "install", "-q", *extra, "imageio-ffmpeg"], capture_output=True).returncode == 0:
                break
        import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def page_for(p, work, meta):
    b = launch(p)
    pg = b.new_page(viewport={"width": meta["W"], "height": meta["H"]}, device_scale_factor=1)
    pg.goto((pathlib.Path(work) / "scene.html").resolve().as_uri())
    pg.wait_for_function("document.body.dataset.ready==='1'", timeout=60000)
    pg.wait_for_timeout(300)
    return b, pg


def stills(work, times):
    from PIL import Image
    if not ensure_playwright(): sys.exit("NO_RENDERER")
    from playwright.sync_api import sync_playwright
    meta = json.load(open(pathlib.Path(work) / "meta.json"))
    paths = []
    with sync_playwright() as p:
        b, pg = page_for(p, work, meta)
        for t in times:
            pg.evaluate(f"render({t})")
            fp = pathlib.Path(work) / f"still_{t:05.2f}.png"
            pg.screenshot(path=str(fp)); paths.append(fp)
        b.close()
    th = 400; tw = int(th * meta["W"] / meta["H"]); cols = min(6, len(paths))
    sheet = Image.new("RGB", (tw * cols, th * ((len(paths) + cols - 1) // cols)), "black")
    for i, fp in enumerate(paths):
        sheet.paste(Image.open(fp).convert("RGB").resize((tw, th)), ((i % cols) * tw, (i // cols) * th))
    sheet.save(pathlib.Path(work) / "contact.png")
    print("🖼️", pathlib.Path(work) / "contact.png")


def _render_range(work, a, b, out):
    from playwright.sync_api import sync_playwright
    meta = json.load(open(pathlib.Path(work) / "meta.json"))
    fps = meta["fps"]
    ff = subprocess.Popen([ffmpeg_bin(), "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(fps),
                           "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                           "-pix_fmt", "yuv420p", "-r", str(fps), out + ".tmp.mp4"], stdin=subprocess.PIPE)
    with sync_playwright() as p:
        br, pg = page_for(p, work, meta)
        for k in range(a, b):
            pg.evaluate(f"render({k / fps})")
            ff.stdin.write(pg.screenshot(type="jpeg", quality=92))
        br.close()
    ff.stdin.close()
    if ff.wait() == 0: os.replace(out + ".tmp.mp4", out)


def render(work, out, audio=None, jobs=3):
    if not ensure_playwright(): sys.exit("NO_RENDERER")
    work = pathlib.Path(work).resolve()
    out = str(pathlib.Path(out).resolve())
    if audio: audio = str(pathlib.Path(audio).resolve())
    meta = json.load(open(work / "meta.json"))
    n = int(round(meta["total"] * meta["fps"]))
    jobs = max(1, min(jobs, 4))
    cuts = [round(n * i / jobs) for i in range(jobs + 1)]
    parts = [str(work / f"part{i}.mp4") for i in range(jobs)]
    procs = [subprocess.Popen([sys.executable, __file__, "_range", str(work), str(cuts[i]), str(cuts[i + 1]), parts[i]]) for i in range(jobs)]
    if any(pr.wait() != 0 for pr in procs) or not all(os.path.exists(x) for x in parts):
        sys.exit("❌ فشل الرندر")
    lst = work / "parts.txt"
    lst.write_text("".join(f"file '{x}'\n" for x in parts))
    ff = ffmpeg_bin()
    silent = str(work / "video.mp4")
    subprocess.run([ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", silent], check=True)
    if audio:
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", silent, "-i", audio, "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", out], check=True)
    else:
        shutil.copy(silent, out)
    print(f"🎬 {out} · {meta['total']:.1f}s · {meta['W']}x{meta['H']}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a: print(__doc__); sys.exit(1)
    cmd = a[0]
    if cmd == "build": build(a[1], a[2])
    elif cmd == "stills": stills(a[1], [float(x) for x in a[2:]])
    elif cmd == "_range": _render_range(a[1], int(a[2]), int(a[3]), a[4])
    elif cmd in ("render", "all"):
        audio = a[a.index("--audio") + 1] if "--audio" in a else None
        jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 3
        if cmd == "all":
            build(a[1], a[2]); render(a[2], a[3], audio, jobs)
        else:
            render(a[1], a[2], audio, jobs)
    else:
        print(__doc__); sys.exit(1)

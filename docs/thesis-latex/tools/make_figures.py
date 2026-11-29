"""Charts and algorithm illustrations for the thesis (matplotlib).

Vector PDFs for the LaTeX thesis (figures/*.pdf). Run with the worker's Python
environment from the repository root, so the
pipeline's own code (pitch geometry, formation templates) is used:

    venv/Scripts/python docs/thesis-latex/tools/make_figures.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Ellipse, FancyBboxPatch
from scipy.optimize import linear_sum_assignment

REPO = Path(__file__).resolve().parents[3]  # docs/thesis-latex/tools -> repository root
sys.path.insert(0, str(REPO / "worker"))
from src import config  # noqa: E402
from src.clustering import _normalise_shape, formation_template  # noqa: E402
from src.homography import PitchDimensions  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "figures"
RESULTS = REPO / "storage" / "results"
SHOWCASE = "cmw1hnfoj000130rve1d3g2s7"  # Bundesliga clip 1 (sample)
CLIPS = {
    "Clip 1 (sample)": "cmw1hnfoj000130rve1d3g2s7",
    "Clip 2 (08fd33_0)": "cmw1hnfxm000230rvzjwi8jlh",
    "Clip 3 (121364_0)": "cmw1hng61000330rvlu25c485",
    "Clip 4 (2e57b9_0)": "cmw1hngfd000430rvsi9fr1eh",
    "Clip 5 (573e61_0)": "cmw1hngo5000530rvrknmt5li",
}
# TrueType fonts embedded in the PDF (type 42), so the text stays selectable and sharp.
plt.rcParams.update({"font.family": "Arial", "font.size": 13, "figure.dpi": 200, "pdf.fonttype": 42})
GRASS, LINE = "#3f8f4a", "white"


def draw_pitch(ax, pitch: PitchDimensions) -> None:
    ax.add_patch(plt.Rectangle((-3, -3), pitch.length + 6, pitch.width + 6, color=GRASS, zorder=0))
    for segment in pitch.line_segments():
        ax.plot(segment[:, 0], segment[:, 1], color=LINE, lw=1.2, zorder=1)
    ax.set_xlim(-4, pitch.length + 4)
    ax.set_ylim(-4, pitch.width + 4)
    ax.set_aspect("equal")
    ax.axis("off")


def pitch_keypoints() -> None:
    pitch = PitchDimensions()
    fig, ax = plt.subplots(figsize=(8, 5.4))
    draw_pitch(ax, pitch)
    for i, (x, y) in enumerate(pitch.keypoints, start=1):
        ax.scatter(x, y, s=60, color="#facc15", edgecolor="black", zorder=3)
        ax.annotate(str(i), (x, y), xytext=(4, 4), textcoords="offset points", fontsize=10.5,
                    color="white", weight="bold", zorder=4)
    ax.set_title("The 32 pitch landmarks located by the keypoint model (pitch metres)")
    ax.text(0, -3.6, "x = 0 m", color="white", fontsize=10.5)
    ax.text(pitch.length - 8, -3.6, "x = 105 m", color="white", fontsize=10.5)
    fig.savefig(OUT / "pitch_keypoints.pdf", bbox_inches="tight")
    plt.close(fig)


def formation_templates() -> None:
    fig, axes = plt.subplots(3, 3, figsize=(8, 8))
    for ax, name in zip(axes.flat, config.FORMATIONS):
        slots = formation_template(name)
        ax.add_patch(plt.Rectangle((-0.1, -0.1), 1.2, 1.2, color=GRASS))
        ax.scatter(slots[:, 1], slots[:, 0], s=90, color="white", edgecolor="black", zorder=3)
        ax.set_title(name, fontsize=14, weight="bold")
        ax.set_xlim(-0.12, 1.12)
        ax.set_ylim(-0.12, 1.12)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
    fig.suptitle("Formation templates (depth 0 = defensive line, bottom; width across)", y=0.995)
    fig.tight_layout()
    fig.savefig(OUT / "formation_templates.pdf", bbox_inches="tight")
    plt.close(fig)


def formation_matching() -> None:
    """Re-run the matching for one real window of clip 1 and draw the assignment."""
    results = json.loads((RESULTS / f"{SHOWCASE}.json").read_text(encoding="utf-8"))
    pitch = PitchDimensions()
    window = next(w for w in results["formations"]["windows"] if w["formation"] and w["team"] == 1)
    defends = {t["id"]: t["defends"] for t in results["teams"]}
    positions: dict[int, list[tuple[float, float]]] = {}
    for frame in results["frames"]:
        if not window["start"] <= frame["t"] < window["end"]:
            continue
        # Person rows: [id, team, role, x1, y1, x2, y2, pitchX, pitchY, position?]
        for row in frame["p"]:
            pid, team, role, px, py = row[0], row[1], row[2], row[7], row[8]
            if team == window["team"] and role == 0 and px is not None:
                positions.setdefault(pid, []).append((px, py))
    frames = sum(window["start"] <= f["t"] < window["end"] for f in results["frames"])
    means = [np.mean(v, axis=0) for v in positions.values() if len(v) >= 0.5 * frames]
    means = sorted(means, key=lambda m: -len(m))[:10]
    points = np.array(means)
    if defends[window["team"]] == "right":  # rotate so the team attacks upwards
        points = np.column_stack([pitch.length - points[:, 0], pitch.width - points[:, 1]])
    observed = _normalise_shape(np.column_stack([points[:, 0], points[:, 1]]))

    fig, axes = plt.subplots(1, 2, figsize=(9, 4.6), gridspec_kw={"width_ratios": [1.4, 1]})
    for ax, name in zip(axes, [window["formation"], window["runnerUp"]]):
        template = formation_template(name)
        dist = np.linalg.norm(observed[:, None, :] - template[None, :, :], axis=2)
        rows, cols = linear_sum_assignment(dist)
        ax.add_patch(plt.Rectangle((-0.1, -0.1), 1.2, 1.2, color=GRASS))
        for r, c in zip(rows, cols):
            ax.plot([observed[r, 1], template[c, 1]], [observed[r, 0], template[c, 0]], color="#facc15", lw=1.5)
        ax.scatter(template[:, 1], template[:, 0], s=110, facecolor="none", edgecolor="white", lw=2, label="template slot")
        ax.scatter(observed[:, 1], observed[:, 0], s=60, color="#ef4444", edgecolor="black", zorder=3, label="player (mean position)")
        ax.set_title(f"{name}: mean distance {dist[rows, cols].mean():.3f}")
        ax.set_xlim(-0.12, 1.12)
        ax.set_ylim(-0.12, 1.12)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
    legend = axes[0].legend(loc="lower center", bbox_to_anchor=(0.5, -0.22), ncol=2, fontsize=10.5, facecolor=GRASS, edgecolor=GRASS)
    for text in legend.get_texts():
        text.set_color("white")
    fig.suptitle(f"Clip 1, Team B, {window['start']:.0f}–{window['end']:.0f} s: best template vs runner-up")
    fig.tight_layout()
    fig.savefig(OUT / "formation_matching.pdf", bbox_inches="tight")
    plt.close(fig)


def performance() -> None:
    labels = ["3 s clip, Quick", "30 s clip, Standard"]
    cpu = [60, 25 * 60]  # laptop i7-1255U (44-75 s; ~25 min)
    gpu = [5.1, 40]  # RunPod NVIDIA L4
    fig, ax = plt.subplots(figsize=(7, 3.4))
    y = np.arange(len(labels))
    ax.barh(y + 0.2, cpu, height=0.38, color="#94a3b8", label="Laptop CPU (Intel i7-1255U)")
    ax.barh(y - 0.2, gpu, height=0.38, color="#10b981", label="Cloud GPU (NVIDIA L4)")
    for yi, c, g in zip(y, cpu, gpu):
        ax.text(c * 1.1, yi + 0.2, f"{c / 60:.0f} min" if c >= 120 else f"~{c:.0f} s", va="center")
        ax.text(g * 1.1, yi - 0.2, f"{g:.0f} s  ({c / g:.0f}× faster)", va="center")
    ax.set_xscale("log")
    ax.set_xlim(1, 20000)
    ax.set_yticks(y, labels)
    ax.set_xlabel("Processing time (seconds, logarithmic scale)")
    ax.legend(loc="lower right", frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "performance.pdf", bbox_inches="tight")
    plt.close(fig)


def use_case_diagram() -> None:
    fig, ax = plt.subplots(figsize=(10, 8))
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 8.6)
    ax.axis("off")
    ax.add_patch(FancyBboxPatch((2.15, 0.2), 6.75, 8.2, boxstyle="round,pad=0.02", fc="#f8fafc", ec="#475569"))
    ax.text(5.5, 8.12, "Tactical Eye", ha="center", weight="bold", fontsize=15)

    def actor(x, y, name):
        ax.add_patch(plt.Circle((x, y + 0.42), 0.13, fill=False, lw=1.5))
        ax.plot([x, x], [y + 0.29, y - 0.05], color="black", lw=1.5)
        ax.plot([x - 0.22, x + 0.22], [y + 0.18, y + 0.18], color="black", lw=1.5)
        ax.plot([x, x - 0.18], [y - 0.05, y - 0.35], color="black", lw=1.5)
        ax.plot([x, x + 0.18], [y - 0.05, y - 0.35], color="black", lw=1.5)
        ax.text(x, y - 0.6, name, ha="center", va="top", fontsize=11.5)

    # Each use case is an oval; the two columns have room for the larger print text.
    widths = {}
    def case(x, y, text, width):
        ax.add_patch(Ellipse((x, y), width, 0.55, fc="white", ec="#0f766e", lw=1.3))
        ax.text(x, y, text, ha="center", va="center", fontsize=10.5)
        widths[text] = width
        return x, y

    user_cases = ["Log out", "Upload match video", "Follow progress live", "Cancel analysis",
                  "List own matches", "Watch video with overlays", "Toggle layers / heatmaps",
                  "Inspect a position", "View summary & formations", "Generate AI coaching report",
                  "Re-analyse match", "Delete match"]
    left = [(name, 7.55 - 0.62 * i) for i, name in enumerate(user_cases)]
    right = [("Register", 7.4), ("Log in", 6.75), ("Analyse video", 5.0), ("Report progress", 4.35),
             ("Deploy with Docker", 2.75), ("Check /api/health", 2.1), ("Enable GPU / LLM", 1.45)]
    pos = {name: case(4.0, y, name, 3.3) for name, y in left} | {name: case(7.4, y, name, 2.55) for name, y in right}

    user, worker = "Registered user\n(coach / analyst)", "AI worker\n(system)"
    actors = {user: (0.9, 4.2), "Visitor": (10.1, 6.9), worker: (10.1, 4.5), "Operator": (10.1, 1.9)}
    for name, (x, y) in actors.items():
        actor(x, y, name)
    links = {
        "Visitor": ["Register", "Log in"],
        user: user_cases,
        worker: ["Analyse video", "Report progress"],
        "Operator": ["Deploy with Docker", "Check /api/health", "Enable GPU / LLM"],
    }
    for name, cases in links.items():
        ax0, ay0 = actors[name]
        for c in cases:
            cx, cy = pos[c]
            edge = cx - widths[c] / 2 if cx > ax0 else cx + widths[c] / 2
            ax.plot([ax0 + (0.3 if cx > ax0 else -0.3), edge], [ay0 + 0.1, cy], color="#64748b", lw=0.8)
    fig.savefig(OUT / "usecase.pdf", bbox_inches="tight")
    plt.close(fig)


def long_video_stages() -> None:
    """Where the time goes on a full half (NVIDIA L4), per pipeline stage.

    Seconds measured by the worker (summary.stageSeconds) on 4 November 2026.
    """
    stages = ["Playback copy (CPU)", "Detection + tracking", "Pitch mapping", "Teams", "Tactics", "Saving"]
    halves = {
        "Barcelona – Real Madrid\n47:20 · 1080p · 25 fps": [910.5, 1900.7, 259.3, 94.5, 38.5, 32.1],
        "PSG – Barcelona\n48:14 · 720p · 50 fps": [661.1, 1851.1, 231.5, 91.2, 41.6, 33.0],
    }
    colours = ["#94a3b8", "#10b981", "#0ea5e9", "#f59e0b", "#a855f7", "#64748b"]
    fig, ax = plt.subplots(figsize=(7.2, 3.3))
    for row, (label, seconds) in enumerate(halves.items()):
        left = 0.0
        for stage, value, colour in zip(stages, seconds, colours):
            ax.barh(row, value / 60, left=left, color=colour, height=0.55, label=stage if row == 0 else None)
            if value > 200:
                ax.text(left + value / 120, row, f"{value / 60:.1f}", ha="center", va="center", color="white", fontsize=11.5)
            left += value / 60
        ax.text(left + 0.6, row, f"{left:.0f} min", va="center", fontsize=11.5)
    ax.set_yticks(range(len(halves)), list(halves))
    ax.invert_yaxis()
    ax.set_xlabel("Processing time on an NVIDIA L4 (minutes)")
    ax.set_xlim(0, 62)
    ax.legend(ncol=3, fontsize=10.5, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.3))
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "long_video_stages.pdf", bbox_inches="tight")
    plt.close(fig)


def camera_wobble() -> None:
    """Camera-model wobble on the first half before and after smoothing."""
    data = json.loads((Path(__file__).parent / "data" / "camera_wobble.json").read_text(encoding="utf-8"))
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    ax.plot(data["before"], data["percentiles"], color="#ef4444", label="fitted per frame (before)")
    ax.plot(data["after"], data["percentiles"], color="#10b981", label="smoothed over 1.5 s (after)")
    ax.set_xscale("log")
    ax.set_xlim(0.5, 3000)
    ax.set_ylim(0, 100)
    ax.set_xlabel("Wobble of the drawing between camera updates (pixels, log scale)")
    ax.set_ylabel("Share of updates (%)")
    for q in (95,):
        index = data["percentiles"].index(q)
        for key, colour in (("before", "#ef4444"), ("after", "#10b981")):
            ax.plot(data[key][index], q, "o", color=colour)
            ax.annotate(f"{data[key][index]:.0f} px", (data[key][index], q), textcoords="offset points",
                        xytext=(6, -12), fontsize=10.5, color=colour)
    ax.axhline(95, color="#cbd5e1", lw=0.8, ls="--")
    ax.legend(frameon=False, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "camera_wobble.pdf", bbox_inches="tight")
    plt.close(fig)


def clip_statistics() -> None:
    """Print the per-clip numbers used in the testing chapter."""
    for label, match_id in CLIPS.items():
        r = json.loads((RESULTS / f"{match_id}.json").read_text(encoding="utf-8"))
        windows = r["formations"]["windows"]
        classified = [w for w in windows if w["formation"]]
        players = [p for p in r["players"] if p["role"] == "player"]
        per_team = {t: sum(p["team"] == t for p in players) for t in (0, 1)}
        unassigned = sum(p["team"] == -1 for p in players)
        ball = sum(f["b"] is not None for f in r["frames"]) / len(r["frames"])
        print(f"{label}: frames={len(r['frames'])} validH={r['homography']['validShare']} "
              f"reprojErr={r['homography']['meanReprojectionErrorM']} tracks/team={per_team} "
              f"unassigned={unassigned} windows={len(classified)}/{len(windows)} "
              f"changes={len(r['formations']['changes'])} ballRows={ball:.2f} "
              f"margins={[w['confidenceMargin'] for w in classified]}")


def wireframes() -> None:
    """Simple screen plans of the four main pages: grey boxes with labels, no styling."""
    fig, axes = plt.subplots(2, 2, figsize=(12, 7.6))

    def box(ax, x, y, w, h, text="", dashed=False, filled=False, size=11):
        # One labelled rectangle of a wireframe (coordinates: 0-100 wide, 0-62 high)
        ax.add_patch(plt.Rectangle((x, y), w, h, fill=filled, facecolor="#d9d9d9", edgecolor="#555",
                                   linewidth=1.2, linestyle="--" if dashed else "-"))
        if text:
            ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, color="#222")

    def page(ax, title, header=True):
        # Browser frame of a page, with the shared header bar when logged in
        ax.set_xlim(0, 100), ax.set_ylim(0, 62), ax.set_aspect("equal"), ax.axis("off")
        ax.set_title(title, fontsize=14, pad=6)
        box(ax, 0, 0, 100, 62)
        if header:
            box(ax, 0, 56, 100, 6, filled=True)
            ax.text(2, 59, "Tactical Eye   Matches   Upload", va="center", fontsize=10)
            ax.text(98, 59, "name · Log out", va="center", ha="right", fontsize=10)

    # (a) Log-in page: illustration on the left, form on the right
    ax = axes[0][0]
    page(ax, "(a) Log in / register", header=False)
    box(ax, 4, 6, 42, 50, "chalk pitch\nillustration", dashed=True)
    ax.text(58, 50, "Log in", fontsize=12, weight="bold")
    box(ax, 58, 38, 36, 6, "E-mail")
    box(ax, 58, 29, 36, 6, "Password")
    box(ax, 58, 19, 36, 6, "Log in", filled=True)
    ax.text(58, 11, "New here? Create an account", fontsize=10)

    # (b) Match list: one row per match
    ax = axes[0][1]
    page(ax, "(b) Match list")
    ax.text(4, 50, "Matches", fontsize=12, weight="bold")
    box(ax, 74, 47, 22, 6, "+ Upload a match", filled=True, size=10)
    for i, y in enumerate((36, 27, 18, 9)):
        box(ax, 4, y, 92, 8)
        ax.text(6, y + 4, "title · date · size", va="center", fontsize=10)
        ax.text(43, y + 4, "formations", va="center", fontsize=10)
        ax.text(62, y + 4, "status", va="center", fontsize=10, style="italic")
        ax.text(73, y + 4, "Delete", va="center", fontsize=10)
        box(ax, 84, y + 1.5, 11, 5, "Open", size=9)

    # (c) Upload page: three numbered steps and a tips box
    ax = axes[1][0]
    page(ax, "(c) Upload")
    ax.text(4, 51, "Upload a match", fontsize=12, weight="bold")
    box(ax, 4, 34, 62, 13, "1  drop or choose the video", dashed=True)
    box(ax, 4, 24, 62, 6, "2  title")
    box(ax, 4, 13, 30, 8, "3  Standard", size=10)
    box(ax, 36, 13, 30, 8, "Quick", size=10)
    box(ax, 4, 3, 30, 7, "Upload and analyse", filled=True, size=10)
    box(ax, 70, 24, 26, 23, "tips for\ngood results", dashed=True, size=10)

    # (d) Match page: video with controls, tactical board, tabs
    ax = axes[1][1]
    page(ax, "(d) Analysis of a match")
    ax.text(4, 51, "Match title · status", fontsize=12, weight="bold")
    box(ax, 80, 49, 16, 5, "Re-analyse", size=10)
    box(ax, 4, 22, 58, 25, "video with overlays\n(full-screen button)")
    box(ax, 4, 16, 58, 5, "play · ±1 frame · seek bar · speed", size=9)
    box(ax, 4, 10, 58, 5, "layer buttons", size=9)
    box(ax, 65, 22, 31, 25, "tactical board")
    box(ax, 65, 10, 15, 11, "formation\nTeam A", size=9)
    box(ax, 81, 10, 15, 11, "formation\nTeam B", size=9)
    box(ax, 4, 2, 92, 6, "tabs: Summary · Player · AI coaching report", size=10)

    fig.tight_layout()
    fig.savefig(OUT / "wireframes.pdf", bbox_inches="tight")
    plt.close(fig)


def class_diagram() -> None:
    """UML class diagram of the worker, drawn by hand so it fits one page.

    Notation (standard UML): + public, - private; underlined = static; /name =
    derived (a Python property); [0..1] = may be None. Filled diamond =
    composition, hollow diamond = aggregation, plain solid line = association,
    hollow triangle = generalization, dashed line = dependency with its
    stereotype. Open arrowheads show navigability (which side knows the other).
    Multiplicities sit at both ends of every structural relationship. The
    figure is drawn at the size it is printed. Coordinates are in inches,
    measured downwards from the top (so y values are negative).
    """
    W = 5.9  # inches: the text width of the thesis
    FONT, LINE = 6.0, 0.094  # font size (pt) and line height (inches)
    INK, PAPER = "#222", "white"
    fig = plt.figure(figsize=(W, 9))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.axis("off")
    renderer = fig.canvas.get_renderer()

    def text_width(s: str) -> float:
        # Width of a text in inches (measured by drawing it invisibly)
        t = ax.text(0, 0, s, fontsize=FONT)
        width = t.get_window_extent(renderer).width / fig.dpi
        t.remove()
        return width

    def uml(x, top, w, name, stereotype=None, attributes=(), methods=(), header_only=False):
        # One class box: stereotype and name, then attributes, then methods.
        # Lines starting with spaces continue the line above (drawn indented);
        # a line given as ("text", True) is static and is underlined, as UML requires.
        head = (2 if stereotype else 1) * LINE + 0.05
        body_a = 0 if header_only else (len(attributes) * LINE + 0.04 if attributes else 0.05)
        body_m = 0 if header_only else (len(methods) * LINE + 0.04 if methods else 0.05)
        h = head + body_a + body_m
        y = top - h
        ax.add_patch(plt.Rectangle((x, y), w, h, facecolor=PAPER, edgecolor=INK, lw=0.7, zorder=2))
        ax.add_patch(plt.Rectangle((x, top - head), w, head, facecolor="#e6eef8", edgecolor=INK, lw=0.7, zorder=2))
        if stereotype:
            ax.text(x + w / 2, top - 0.025 - LINE / 2, f"«{stereotype}»", ha="center", va="center",
                    fontsize=FONT, zorder=3)
        ax.text(x + w / 2, top - head + 0.025 + LINE / 2, name, ha="center", va="center", fontsize=FONT,
                weight="bold", zorder=3)
        if not header_only:
            ax.plot([x, x + w], [y + body_m, y + body_m], color=INK, lw=0.5, zorder=3)

        def rows(lines, first_y):
            for i, line in enumerate(lines):
                text, static = line if isinstance(line, tuple) else (line, False)
                ty = first_y - (i + 0.5) * LINE
                x0 = x + (0.14 if text.startswith(" ") else 0.04)
                ax.text(x0, ty, text.strip(), va="center", fontsize=FONT, zorder=3)
                width = text_width(text.strip())
                if x0 + width > x + w - 0.02:  # warn while drawing if a line does not fit its box
                    print(f"  does not fit in {name}: {text.strip()}")
                if static:
                    ax.plot([x0, x0 + width], [ty - 0.04, ty - 0.04], color=INK, lw=0.4, zorder=3)

        if not header_only:
            rows(attributes, top - head - 0.02)
            rows(methods, y + body_m - 0.02)
        return {"x": x, "y": y, "w": w, "top": top, "right": x + w, "cx": x + w / 2, "cy": y + h / 2}

    def package(boxes, name, pad=0.06):
        # UML package around the given boxes: a frame with the module's file name on a tab
        x = min(b["x"] for b in boxes) - pad
        right = max(b["right"] for b in boxes) + pad
        y = min(b["y"] for b in boxes) - pad
        top = max(b["top"] for b in boxes) + pad
        ax.add_patch(plt.Rectangle((x, y), right - x, top - y, facecolor="#f6f6f6", edgecolor="#999", lw=0.6, zorder=0))
        tab_h = LINE + 0.03
        ax.add_patch(plt.Rectangle((x, top), text_width(name) + 0.12, tab_h, facecolor="#f6f6f6", edgecolor="#999",
                                   lw=0.6, zorder=0))
        ax.text(x + 0.06, top + tab_h / 2, name, va="center", fontsize=FONT, style="italic", zorder=1)
        return {"x": x, "y": y, "right": right, "top": top + tab_h}

    def note(x, top, w, lines, attach=None):
        # UML note: a box with a folded corner, joined to its element by a dashed line
        h = len(lines) * LINE + 0.06
        fold = 0.06
        corner = [(x, top - h), (x + w, top - h), (x + w, top - fold), (x + w - fold, top), (x, top)]
        ax.add_patch(plt.Polygon(corner, closed=True, facecolor="#fffbe6", edgecolor="#777", lw=0.6, zorder=2))
        ax.plot([x + w - fold, x + w - fold, x + w], [top, top - fold, top - fold], color="#777", lw=0.6, zorder=2)
        for i, line in enumerate(lines):
            ax.text(x + 0.04, top - 0.03 - (i + 0.5) * LINE, line, va="center", fontsize=FONT, zorder=3)
            if 0.04 + text_width(line) > w - 0.02:
                print(f"  does not fit in note: {line}")
        if attach:
            ax.plot(*zip(*attach), color="#777", lw=0.6, linestyle=(0, (2, 2)), zorder=1)
        return {"x": x, "y": top - h, "w": w, "top": top, "right": x + w, "cx": x + w / 2}

    def small(x, y, s, ha="center"):
        # a multiplicity, role name or stereotype on a line, on a white background
        ax.text(x, y, s, ha=ha, va="center", fontsize=FONT, zorder=4,
                bbox=dict(facecolor=PAPER, edgecolor="none", pad=0.25))

    def head(at, frm, kind):
        # Draw the end symbol at point `at`, for a line arriving from point `frm`
        dx, dy = at[0] - frm[0], at[1] - frm[1]
        length = (dx * dx + dy * dy) ** 0.5
        ux, uy = dx / length, dy / length  # direction of travel
        px, py = -uy, ux  # perpendicular
        if kind == "open":  # navigability / dependency arrow
            a = 0.065
            for side in (1, -1):
                ax.plot([at[0], at[0] - ux * a + px * a * 0.45 * side], [at[1], at[1] - uy * a + py * a * 0.45 * side],
                        color=INK, lw=0.7, zorder=3)
        elif kind == "triangle":  # generalization: hollow triangle at the parent
            a = 0.085
            pts = [at, (at[0] - ux * a + px * a * 0.55, at[1] - uy * a + py * a * 0.55),
                   (at[0] - ux * a - px * a * 0.55, at[1] - uy * a - py * a * 0.55)]
            ax.add_patch(plt.Polygon(pts, closed=True, facecolor=PAPER, edgecolor=INK, lw=0.7, zorder=3))
        else:  # composition (filled) or aggregation (hollow) diamond at the whole
            a = 0.12
            mid = (at[0] - ux * a / 2, at[1] - uy * a / 2)
            pts = [at, (mid[0] + px * a * 0.28, mid[1] + py * a * 0.28), (at[0] - ux * a, at[1] - uy * a),
                   (mid[0] - px * a * 0.28, mid[1] - py * a * 0.28)]
            ax.add_patch(plt.Polygon(pts, closed=True, facecolor=INK if kind == "filled" else PAPER, edgecolor=INK,
                                     lw=0.7, zorder=3))

    def relation(points, kind, labels=()):
        # One relationship line through `points`, from source to target.
        #   kind: "dependency" (dashed, open arrow), "association" (solid, open arrow = navigable),
        #   "composition"/"aggregation" (diamond at the source = the whole, open arrow at the part),
        #   "generalization" (hollow triangle at the target = the parent).
        # labels: (text, x, y) placed at absolute positions (multiplicities, roles, stereotypes).
        xs, ys = zip(*points)
        ax.plot(xs, ys, color=INK, lw=0.7, linestyle=(0, (3, 2)) if kind == "dependency" else "-", zorder=1)
        head(points[-1], points[-2], "triangle" if kind == "generalization" else "open")
        if kind in ("composition", "aggregation"):
            head(points[0], points[1], "filled" if kind == "composition" else "hollow")
        for text, lx, ly in labels:
            small(lx, ly, text)

    # ------------------------------------------------------------------ boxes
    L, M, R = 0.08, 2.15, 4.12  # left edges of the three columns
    WL, WM, WR = 1.8, 1.62, 1.72  # their widths

    pipe = uml(0.85, -0.06, 4.2, "pipeline", "utility", (),
               ["+run_analysis(video_path: Path, output_path: Path, playback_path: Path,",
                "      progress: ProgressCallback [0..1], mode: str): dict[str, Any]"])
    row = pipe["y"] - 0.48

    # left column: detector.py and tracker.py
    det = uml(L, row, WL, "FootballDetector", None,
              ["+model: YOLO", "+imgsz: int", "+iou: float", "+device: str [0..1]",
               "+class_confidence: dict[int, float]", "-_class_map: ndarray"],
              ["+detect(frame: ndarray): Detections", "+detect_batch(frames: Sequence[ndarray])",
               "      : list[Detections]", ("-_build_class_map(model_names:", True),
               ("      dict[int, str]): ndarray", True), "-_postprocess(result: Results)", "      : Detections"])
    det_pkg = package([det], "detector.py")
    trk_fn = uml(L, det["y"] - 0.36, WL, "tracker", "utility", (),
                 ["+iter_tracks(video_path: Path,", "      detector: FootballDetector,",
                  "      tracker: FootballTracker [0..1],", "      stride: int): Iterator[FrameTracks]"])
    trk = uml(L + 0.2, trk_fn["y"] - 0.27, WL - 0.2, "FootballTracker", None,
              ["-_tracker_kwargs: dict[str, Any]", "-_tracker: ByteTrackTracker"],
              ["+update(detections: Detections,", "      timestamp: float [0..1])",
               "      : tuple[Detections, Detections]", "+reset(): None",
               ("-_select_ball(balls: Detections)", True), ("      : Detections", True)])
    bt = uml(L + 0.2, trk["y"] - 0.28, WL - 0.2, "ByteTrackTracker", "external", header_only=True)
    ftr = uml(L + 0.2, bt["y"] - 0.2, WL - 0.2, "FrameTracks", "dataclass",
              ["+frame_idx: int", "+timestamp: float", "+frame: ndarray", "+people: Detections",
               "+ball: Detections"])
    trk_pkg = package([trk_fn, trk, bt, ftr], "tracker.py")

    # middle column: homography.py (the keypoint model, the functions, the estimator)
    pkd = uml(M, row, WM, "PitchKeypointDetector", None,
              ["+model: YOLO", "+imgsz: int", "+device: str [0..1]"],
              ["+detect_batch(frames:", "      Sequence[ndarray])", "      : list[tuple[ndarray, ndarray]]"])
    yolo = uml(M + 0.35, pkd["y"] - 0.32, WM - 0.35, "YOLO", "external", header_only=True)
    hom_fn = uml(M, yolo["y"] - 0.36, WM, "homography", "utility", (),
                 ["+iter_homographies(video_path: Path,", "      keypoint_detector:",
                  "      PitchKeypointDetector, estimator:", "      HomographyEstimator [0..1],",
                  "      stride: int)", "      : Iterator[FrameHomography]",
                  "+project_tracks(tracks: DataFrame,",
                  "      homographies: DataFrame)", "      : DataFrame"])
    est = uml(M, hom_fn["y"] - 0.3, WM, "HomographyEstimator", None,
              ["+pitch: PitchDimensions", "+keypoint_confidence: float", "+ransac_threshold: float",
               "+max_reuse: int", "-_pitch_keypoints: ndarray", "-_last: Homography [0..1]", "-_reuse_count: int"],
              ["+update(xy: ndarray,", "      confidence: ndarray)", "      : tuple[Homography [0..1], bool]",
               "+reset(): None"])
    n1 = note(M, est["y"] - 0.14, WM, ["When a frame's keypoints are unusable,",
                                       "the last homography is reused for at", "most max_reuse (10) frames."],
              attach=[(M + 0.3, est["y"] - 0.14), (M + 0.3, est["y"])])

    # right column: the data classes of homography.py
    fho = uml(R, row, WR, "FrameHomography", "dataclass",
              ["+frame_idx: int", "+frame: ndarray", "+keypoints_xy: ndarray", "+keypoints_conf: ndarray",
               "+homography: Homography [0..1]", "+reused: bool"])
    hom = uml(R, fho["y"] - 0.32, WR, "Homography", "dataclass",
              ["+matrix: ndarray", "+n_keypoints: int", "+n_inliers: int", "+reprojection_error: float"],
              [("+fit(image_points: ndarray,", True), ("      pitch_points: ndarray,", True),
               ("      ransac_threshold: float,", True), ("      min_hull_area: float)", True),
               ("      : Homography [0..1]", True),
               "+image_to_pitch(points: ndarray)", "      : ndarray", "+pitch_to_image(points: ndarray)",
               "      : ndarray"])
    pdim = uml(R, hom["y"] - 0.26, WR, "PitchDimensions", "dataclass",
               ["+length: float = 105.0", "+width: float = 68.0", "+penalty_area_length: float = 16.5",
                "+penalty_area_width: float = 40.32", "+goal_area_length: float = 5.5",
                "+goal_area_width: float = 18.32", "+penalty_spot_distance: float = 11.0",
                "+centre_circle_radius: float = 9.15", "+/keypoints: ndarray"],
               ["+line_segments(circle_points: int = 64)", "      : list[ndarray]"])
    hom_pkg = package([pkd, yolo, hom_fn, est, n1, fho, hom, pdim], "homography.py")

    # bottom: clustering.py and positions.py
    bottom_row = min(trk_pkg["y"], hom_pkg["y"]) - 0.34
    clu_fn = uml(L, bottom_row, WL + 0.1, "clustering", "utility", (),
                 ["+assign_teams(tracks: DataFrame,", "      jersey_features: DataFrame)", "      : TeamAssignment",
                  "+detect_formations(tracks: DataFrame)", "      : FormationResult"])
    team = uml(L, clu_fn["y"] - 0.27, WL + 0.1, "TeamAssignment", "dataclass",
               ["+track_teams: dict[int, int]", "+team_colours_bgr: ndarray", "+agreement: Series",
                "+referee_ids: frozenset[int]"],
               ["+team_colour_hex(team: int): str"])
    form = uml(M + 0.12, bottom_row, WM - 0.12, "FormationResult", "dataclass",
               ["+windows: DataFrame", "+positions: DataFrame", "+/changes: DataFrame"])
    n3 = note(M + 0.12, form["y"] - 0.14, WM - 0.12, ["A formation change counts only", "after it holds for 20 s."],
              attach=[(M + 0.9, form["y"] - 0.14), (M + 0.9, form["y"])])
    n2 = note(M + 0.12, team["y"] + 0.42, WM - 0.12, ["Tracks in referee_ids wear the", "referees' kit; they get no team."],
              attach=[(M + 0.12, team["y"] + 0.3), (team["right"], team["y"] + 0.3)])
    clu_pkg = package([clu_fn, team, form, n3, n2], "clustering.py")
    pos_fn = uml(R + 0.04, bottom_row, WR - 0.04, "positions", "utility", (),
                 ["+assign_positions(tracks: DataFrame,", "      formations: FormationResult",
                  "      [0..1]): Series"])
    pos_pkg = package([pos_fn], "positions.py")

    # bottom right: the exceptions of cancel.py and remote.py (the one inheritance chain)
    ex_top = pos_pkg["y"] - 0.22
    exc = uml(R, ex_top, 0.78, "Exception", "external", header_only=True)
    rte = uml(R + 0.84, ex_top, 0.88, "RuntimeError", "external", header_only=True)
    ac = uml(R, exc["y"] - 0.22, 0.78, "AnalysisCancelled", header_only=True)
    rae = uml(R + 0.84, rte["y"] - 0.22, 0.88, "RemoteAnalysisError", header_only=True)
    ru = uml(R + 0.84, rae["y"] - 0.22, 0.88, "RemoteUnavailable", header_only=True)
    exc_pkg = package([exc, rte, ac, rae, ru], "cancel.py, remote.py")
    types = note(L, min(clu_pkg["y"], exc_pkg["y"]) - 0.1, W - 2 * L,
                 ["Library types used above: ndarray (NumPy); DataFrame, Series (pandas); Detections (supervision); "
                  "YOLO, Results (Ultralytics);",
                  "ByteTrackTracker (trackers); Path (pathlib); Sequence, Iterable, Iterator (collections.abc); "
                  "Any (typing); ProgressCallback = Callable[[float, str], None]."])

    # ---------------------------------------------------------- relationships
    # the pipeline creates both detectors and calls the module functions (dashed: dependencies)
    relation([(det["cx"], pipe["y"]), (det["cx"], det["top"])], "dependency",
             [("«create»", det["cx"], (pipe["y"] + det_pkg["top"]) / 2)])
    relation([(pkd["cx"], pipe["y"]), (pkd["cx"], pkd["top"])], "dependency",
             [("«create»", pkd["cx"], (pipe["y"] + hom_pkg["top"]) / 2)])
    bus_x = (det_pkg["right"] + hom_pkg["x"]) / 2
    bus_y = bottom_row + 0.2
    ax.plot([bus_x, bus_x], [pipe["y"], bus_y], color=INK, lw=0.7, linestyle=(0, (3, 2)), zorder=1)
    small(bus_x, (pipe["y"] + row) / 2, "«call»")
    relation([(bus_x, trk_fn["top"] - 0.3), (trk_fn["right"], trk_fn["top"] - 0.3)], "dependency")
    relation([(bus_x, hom_fn["top"] - 0.3), (hom_fn["x"], hom_fn["top"] - 0.3)], "dependency")
    ax.plot([clu_fn["cx"], pos_fn["cx"]], [bus_y, bus_y], color=INK, lw=0.7, linestyle=(0, (3, 2)), zorder=1)
    relation([(clu_fn["cx"], bus_y), (clu_fn["cx"], clu_fn["top"])], "dependency")
    relation([(pos_fn["cx"], bus_y), (pos_fn["cx"], pos_fn["top"])], "dependency")

    # compositions: each detector owns its YOLO model, the tracker owns its ByteTrack instance
    y_c = yolo["cy"]
    relation([(det["right"], y_c), (yolo["x"], y_c)], "composition",
             [("1", det["right"] + 0.06, y_c + 0.08), ("1", yolo["x"] - 0.06, y_c - 0.08),
              ("+model", yolo["x"] - 0.17, y_c + 0.08)])
    x_c = yolo["cx"]
    relation([(x_c, pkd["y"]), (x_c, yolo["top"])], "composition",
             [("1", x_c + 0.08, pkd["y"] - 0.07), ("1", x_c + 0.08, yolo["top"] + 0.07),
              ("+model", x_c - 0.22, yolo["top"] + 0.1)])
    x_t = trk["cx"] - 0.3
    relation([(x_t, trk["y"]), (x_t, bt["top"])], "composition",
             [("1", x_t + 0.08, trk["y"] - 0.07), ("1", x_t + 0.08, bt["top"] + 0.07),
              ("-_tracker", x_t + 0.35, (trk["y"] + bt["top"]) / 2)])

    # tracker functions use the detector, create the tracker and the per-frame results
    relation([(trk_fn["cx"], trk_fn["top"]), (trk_fn["cx"], det["y"])], "dependency",
             [("«use»", trk_fn["cx"], (trk_fn["top"] + det["y"]) / 2 - 0.05)])
    x_k = trk["cx"] + 0.35
    relation([(x_k, trk_fn["y"]), (x_k, trk["top"])], "dependency", [("«create»", x_k, (trk_fn["y"] + trk["top"]) / 2)])
    relation([(L + 0.1, trk_fn["y"]), (L + 0.1, ftr["cy"]), (ftr["x"], ftr["cy"])], "dependency")
    ax.text(L + 0.1, (trk_fn["y"] + ftr["cy"]) / 2, "«create»", rotation=90, ha="center", va="center",
            fontsize=FONT, zorder=4, bbox=dict(facecolor=PAPER, edgecolor="none", pad=0.25))

    # homography functions use the keypoint model and create the estimator and the per-frame results
    x_u = M + 0.1
    relation([(x_u, hom_fn["top"]), (x_u, pkd["y"])], "dependency", [("«use»", x_u + 0.02, (hom_fn["top"] + yolo["y"]) / 2)])
    relation([(est["cx"], hom_fn["y"]), (est["cx"], est["top"])], "dependency",
             [("«create»", est["cx"], (hom_fn["y"] + est["top"]) / 2)])
    gap_x = (hom_fn["right"] + fho["x"]) / 2
    y_f = hom_fn["top"] - 0.12
    relation([(hom_fn["right"], y_f), (gap_x, y_f), (gap_x, fho["cy"]), (fho["x"], fho["cy"])], "dependency")
    ax.text(gap_x, (y_f + fho["cy"]) / 2 - 0.3, "«create»", rotation=90, ha="center", va="center", fontsize=FONT,
            zorder=4, bbox=dict(facecolor=PAPER, edgecolor="none", pad=0.25))

    # associations (navigable one way) and the aggregation between the homography classes
    x_h = fho["cx"]
    relation([(x_h, fho["y"]), (x_h, hom["top"])], "association",
             [("0..*", x_h + 0.13, fho["y"] - 0.07), ("0..1", x_h + 0.13, hom["top"] + 0.07),
              ("+homography", x_h - 0.34, (fho["y"] + hom["top"]) / 2)])
    y_l = hom["y"] + 0.2
    relation([(est["right"], y_l), (hom["x"], y_l)], "association",
             [("1", est["right"] + 0.05, y_l + 0.08), ("0..1", hom["x"] - 0.1, y_l + 0.08),
              ("-_last", hom["x"] - 0.12, y_l - 0.08)])
    y_p = pdim["top"] - 0.22
    relation([(est["right"], y_p), (pdim["x"], y_p)], "aggregation",
             [("0..*", est["right"] + 0.12, y_p - 0.08), ("1", pdim["x"] - 0.05, y_p - 0.08),
              ("+pitch", pdim["x"] - 0.14, y_p + 0.08)])

    # clustering functions create the team and formation results; positions functions use the formations
    relation([(clu_fn["cx"], clu_fn["y"]), (clu_fn["cx"], team["top"])], "dependency",
             [("«create»", clu_fn["cx"], (clu_fn["y"] + team["top"]) / 2)])
    y_r = form["top"] - 0.25
    relation([(clu_fn["right"], y_r), (form["x"], y_r)], "dependency", [("«create»", (clu_fn["right"] + form["x"]) / 2, y_r + 0.08)])
    relation([(pos_fn["x"], y_r), (form["right"], y_r)], "dependency", [("«use»", (pos_fn["x"] + form["right"]) / 2, y_r + 0.08)])

    # exceptions: generalization (hollow triangle at the parent)
    relation([(ac["cx"], ac["top"]), (exc["cx"], exc["y"])], "generalization")
    relation([(rae["cx"], rae["top"]), (rte["cx"], rte["y"])], "generalization")
    relation([(ru["cx"], ru["top"]), (rae["cx"], rae["y"])], "generalization")
    relation([(rte["x"], rte["cy"]), (exc["right"], exc["cy"])], "generalization")

    # Fit the page to the drawing; 1 inch of drawing = 1 inch of paper
    bottom = min(types["y"], clu_pkg["y"]) - 0.05
    ax.set_xlim(0, W), ax.set_ylim(bottom, 0)
    fig.set_size_inches(W, -bottom)
    fig.savefig(OUT / "classes_worker.pdf")  # no tight cropping: keeps the 1:1 scale
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    # Figures can be named on the command line to rebuild only those, e.g. "wireframes"
    selected = sys.argv[1:]
    for figure in (pitch_keypoints, formation_templates, formation_matching, performance,
                   use_case_diagram, long_video_stages, camera_wobble, wireframes, class_diagram):
        if not selected or figure.__name__ in selected:
            figure()
    if not selected:
        clip_statistics()

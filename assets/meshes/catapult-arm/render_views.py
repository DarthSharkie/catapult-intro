#!/usr/bin/env python3
"""Draw before and after pictures of the cup.  Needs numpy, pillow and matplotlib:

    python3 assets/meshes/catapult-arm/render_views.py               # every picture
    python3 assets/meshes/catapult-arm/render_views.py --flush-only  # flush_comparison.png
    python3 assets/meshes/catapult-arm/render_views.py --flush-pictures  # images/flush/

Writes into images/ beside this script.  depth_options.png compares the original export (in
original/) with the rim-wall style at depths 1.0, 1.2 and 1.4.  flush_comparison.png compares the
rim-wall and flush OBJ files beside this script, which build_cup.py must have written.  The other
pictures compare the original with ArmatureDeepCup.obj, the 1.0 rim-wall style.

The shaded views come from a small software renderer: colour map over the part colour,
single-sided faces, one light with shadows.  They ignore the normal, roughness and metalness
maps, so they show shape rather than the exact look in Roblox.
"""

import argparse
import contextlib
import importlib.util
import io
import sys
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

HERE = Path(__file__).resolve().parent
RESULT = HERE / "ArmatureDeepCup.obj"
IMAGES = HERE / "images"

sys.dont_write_bytecode = True  # keep __pycache__ out of the asset folder
spec = importlib.util.spec_from_file_location("build_cup", HERE / "build_cup.py")
cup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cup)
SOURCE = cup.SOURCE

PART_COLOUR = np.array([108, 178, 166]) / 255  # the MeshPart's Color
BALL_COLOUR = np.array([205, 120, 70]) / 255
BACKGROUND = np.array([38, 42, 50]) / 255
THROUGH = np.array([235, 40, 150]) / 255  # behind the top view, so that holes show
CUP_Z = -8.8427
RIM_Y = 1.2022
REPORTED_REST = 2.45  # ball centre today, measured on the collision shape in Studio


class Model:
    def __init__(self, path):
        mesh = cup.Mesh(path)
        index = np.array(mesh.faces)
        self.mesh = mesh
        self.p = np.array(mesh.local)[index]
        self.uv = np.array(mesh.data["vt"])[index]
        self.n = np.array(mesh.data["vn"])[index]
        self.rest = cup.resting_height(mesh.local, mesh.faces, (0.0, CUP_Z))


def sphere(centre, radius=cup.BALL_RADIUS, around=96, down=48):
    t = np.linspace(0, np.pi, down + 1)
    a = np.linspace(0, 2 * np.pi, around + 1)
    n = np.stack(
        [np.outer(np.sin(t), np.sin(a)), np.outer(np.cos(t), np.ones_like(a)), np.outer(np.sin(t), np.cos(a))],
        axis=-1,
    )
    tris = []
    for i in range(down):
        for j in range(around):
            quad = n[i, j], n[i + 1, j], n[i + 1, j + 1], n[i, j + 1]
            if i < down - 1:
                tris.append((quad[0], quad[1], quad[2]))
            if i > 0:
                tris.append((quad[0], quad[2], quad[3]))
    normals = np.array(tris)
    return normals * radius + np.array(centre), normals


class Camera:
    def __init__(self, eye, target, up, width, height, fov=None, span=None):
        self.eye, self.width, self.height = np.array(eye, float), width, height
        f = np.array(target, float) - self.eye
        f /= np.linalg.norm(f)
        r = np.cross(f, up)
        r /= np.linalg.norm(r)
        self.basis = np.stack([r, np.cross(r, f), f])
        self.fov, self.span = fov, span

    def project(self, p):
        """Screen x and y, and depth along the view."""
        q = (p - self.eye) @ self.basis.T
        if self.span:  # orthographic, span is the width in studs
            scale = self.width / self.span
            w = np.ones(q.shape[:-1])
        else:
            scale = self.width / 2 / np.tan(np.radians(self.fov) / 2)
            w = q[..., 2]
        x = self.width / 2 + q[..., 0] / w * scale
        y = self.height / 2 - q[..., 1] / w * scale
        return np.stack([x, y], -1), q[..., 2]


def raster(camera, tris, cull=True):
    """Triangle index, barycentric weights and depth for every pixel."""
    xy, z = camera.project(tris)
    depth = np.full((camera.height, camera.width), np.inf)
    ids = np.full(depth.shape, -1)
    bary = np.zeros(depth.shape + (3,))
    for i in range(len(tris)):
        (ax, ay), (bx, by), (cx, cy) = xy[i]
        area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        # screen y points down, so a face seen from its front has negative area
        if abs(area) < 1e-9 or (cull and area > 0):
            continue
        x0, x1 = max(int(min(ax, bx, cx)), 0), min(int(max(ax, bx, cx)) + 2, camera.width)
        y0, y1 = max(int(min(ay, by, cy)), 0), min(int(max(ay, by, cy)) + 2, camera.height)
        if x0 >= x1 or y0 >= y1:
            continue
        px, py = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        w0 = ((bx - px) * (cy - py) - (by - py) * (cx - px)) / area
        w1 = ((cx - px) * (ay - py) - (cy - py) * (ax - px)) / area
        w2 = 1 - w0 - w1
        inside = (w0 >= -1e-7) & (w1 >= -1e-7) & (w2 >= -1e-7)
        w = np.stack([w0, w1, w2], -1)
        if camera.span:
            d = w @ z[i]
        else:
            inverse = w / z[i]
            d = 1 / inverse.sum(-1)
            w = inverse * d[..., None]
        sub = depth[y0:y1, x0:x1]
        hit = inside & (d < sub) & (d > 0)
        sub[hit] = d[hit]
        ids[y0:y1, x0:x1][hit] = i
        bary[y0:y1, x0:x1][hit] = w[hit]
    return ids, bary, depth


def sample(texture, uv):
    h, w = texture.shape[:2]
    x = (uv[:, 0] % 1) * w - 0.5
    y = ((1 - uv[:, 1]) % 1) * h - 0.5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    get = lambda a, b: texture[b % h, a % w]
    top = get(x0, y0) * (1 - fx) + get(x0 + 1, y0) * fx
    low = get(x0, y0 + 1) * (1 - fx) + get(x0 + 1, y0 + 1) * fx
    return top * (1 - fy) + low * fy


TEXTURE = np.array(Image.open(SOURCE.parent / "Armature1_diff.png").convert("RGBA"), float) / 255


def render(
    model,
    camera_args,
    ball=None,
    light=(-0.45, 0.8, -0.35),
    background=BACKGROUND,
    scale=2,
    shading=(0.30, 0.18, 0.62, 0.12),
    shadow=(1600, 14, 1.0),
):
    """`shading` is ambient light, extra light from the sky, the lamp, and light from the viewer.

    `shadow` is the shadow map's size in pixels, the studs it covers and how dark shadows are.
    """
    eye, target, up, width, height, lens = camera_args
    camera = Camera(eye, target, up, width * scale, height * scale, **lens)
    tris, normals = model.p, model.n
    count = len(tris)
    if ball is not None:
        ball_tris, ball_normals = sphere((0, ball, CUP_Z))
        tris = np.concatenate([tris, ball_tris])
        normals = np.concatenate([normals, ball_normals])
    ids, bary, _ = raster(camera, tris)
    image = np.empty(ids.shape + (3,))
    image[:] = background
    mask = ids >= 0
    i, w = ids[mask], bary[mask]
    position = np.einsum("nk,nkj->nj", w, tris[i])
    normal = np.einsum("nk,nkj->nj", w, normals[i])
    normal /= np.linalg.norm(normal, axis=1)[:, None]

    colour = np.tile(BALL_COLOUR, (len(i), 1))
    arm = i < count
    uv = np.einsum("nk,nkj->nj", w[arm], model.uv[i[arm]])
    texel = sample(TEXTURE, uv)
    colour[arm] = PART_COLOUR * (1 - texel[:, 3:]) + texel[:, :3] * texel[:, 3:]

    light = np.array(light) / np.linalg.norm(light)
    # shadow map, seen along the light
    cells, covered, darkness = shadow
    shadow_cam = Camera(
        np.array([0, 0, CUP_Z]) + light * 30,
        (0, 0, CUP_Z),
        (0, 0, 1) if abs(light[2]) < 0.9 else (0, 1, 0),
        cells,
        cells,
        span=covered,
    )
    _, _, shadow_depth = raster(shadow_cam, tris, cull=False)
    xy, d = shadow_cam.project(position + normal * 0.03)
    lit = np.zeros(len(i))
    # softer shadows are also blurred over more of the map
    taps = (-1.5, 0, 1.5) if darkness == 1 else np.linspace(-6, 6, 7)
    for dx in taps:
        for dy in taps:
            sx = np.clip((xy[:, 0] + dx).astype(int), 0, cells - 1)
            sy = np.clip((xy[:, 1] + dy).astype(int), 0, cells - 1)
            lit += d <= shadow_depth[sy, sx] + 0.04
    lit = 1 - darkness * (1 - lit / len(taps) ** 2)
    diffuse = np.clip(normal @ light, 0, 1) * lit
    ambient, from_sky, lamp, from_viewer = shading
    sky = ambient + from_sky * normal[:, 1]
    view = camera.eye - position
    view /= np.linalg.norm(view, axis=1)[:, None]
    facing = np.clip(np.einsum("ij,ij->i", normal, view), 0, 1)
    shade = sky + lamp * diffuse + from_viewer * facing
    half = view + light
    half /= np.linalg.norm(half, axis=1)[:, None]
    gloss = 0.10 * np.clip(np.einsum("ij,ij->i", normal, half), 0, 1) ** 40 * lit
    image[mask] = np.clip(colour * shade[:, None] + gloss[:, None], 0, 1)

    out = Image.fromarray((image * 255).astype(np.uint8))
    return out.resize((width, height), Image.LANCZOS)


def font(size):
    path = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"
    return ImageFont.truetype(str(path), size)


def sheet(rows, path, title):
    """A grid of (caption, image) pairs under one title."""
    w, h = rows[0][0][1].size
    gap, head, cap = 10, 56, 34
    out = Image.new("RGB", (len(rows[0]) * (w + gap) + gap, head + len(rows) * (h + cap + gap)), "white")
    draw = ImageDraw.Draw(out)
    draw.text((gap, 14), title, fill="black", font=font(24))
    for r, row in enumerate(rows):
        for c, (caption, image) in enumerate(row):
            x, y = gap + c * (w + gap), head + r * (h + cap + gap)
            draw.text((x + 4, y + 5), caption, fill="black", font=font(18))
            out.paste(image, (x, y + cap))
    out.save(path)


def shaded_views(before, after):
    def view(eye_offset, width=760, height=560, fov=34, target=(0, 0.3, CUP_Z + 0.5)):
        eye = np.array(target) + eye_offset
        return (eye, target, (0, 1, 0), width, height, {"fov": fov})

    three_quarter = view(np.array([-10.0, 9.0, -9.5]))
    sheet(
        [
            [
                ("Before: empty cup", render(before, three_quarter)),
                ("After: empty cup", render(after, three_quarter)),
            ],
            [
                (f"Before: ball at y {REPORTED_REST:.2f} (as in game today)", render(before, three_quarter, REPORTED_REST)),
                (f"After: ball at y {after.rest:.2f}", render(after, three_quarter, after.rest)),
            ],
        ],
        IMAGES / "three_quarter.png",
        "Three-quarter view (arm runs off to the pivot)",
    )

    low = view(np.array([-15.0, 3.2, -6.0]), fov=28, target=(0, 1.5, CUP_Z))
    sheet(
        [
            [
                (f"Before: ball at y {REPORTED_REST:.2f}", render(before, low, REPORTED_REST)),
                (f"After: ball at y {after.rest:.2f}", render(after, low, after.rest)),
            ]
        ],
        IMAGES / "low_angle.png",
        "Low angle: how far the ball sits down into the cup",
    )

    top = ((0, 20, CUP_Z + 0.6), (0, 0, CUP_Z + 0.6), (0, 0, -1), 720, 720, {"span": 7.6})
    sheet(
        [
            [
                ("Before (pink = seen straight through)", render(before, top, background=THROUGH)),
                ("After", render(after, top, background=THROUGH)),
            ]
        ],
        IMAGES / "top.png",
        "Top view (pivot end of the arm is at the bottom)",
    )

    below = view(np.array([-7.0, -11.0, -7.0]), target=(0, 0.3, CUP_Z + 0.5))
    light = (-0.6, -0.65, -0.2)
    sheet(
        [
            [
                ("Before", render(before, below, light=light, background=THROUGH)),
                ("After", render(after, below, light=light, background=THROUGH)),
            ]
        ],
        IMAGES / "underside.png",
        "Underside (pink = background)",
    )


def section(model, axis, offset):
    """Line segments where the mesh crosses the plane where coordinate `axis` equals `offset`."""
    segments = []
    for tri in model.p:
        d = tri[:, axis] - offset
        points = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            if (d[a] < 0) != (d[b] < 0):
                t = d[a] / (d[a] - d[b])
                points.append(tri[a] + t * (tri[b] - tri[a]))
        if len(points) == 2:
            segments.append(points)
    return np.array(segments)


def loops(segments):
    """Chain segments end to end into closed outlines."""
    left = [list(s) for s in segments]
    while left:
        chain = left.pop()
        while left:
            gap, k, end = min(
                (np.linalg.norm(s[e] - chain[-1]), k, e) for k, s in enumerate(left) for e in (0, 1)
            )
            if gap > 1e-3:
                break
            s = left.pop(k)
            chain.append(s[1 - end])
        yield np.array(chain)


def draw_section(ax, model, axis, offset, horizontal, **style):
    for chain in loops(section(model, axis, offset)):
        ax.fill(chain[:, horizontal], chain[:, 1], **style)


def ball_patch(ax, h, y, **style):
    ax.add_patch(plt.Circle((h, y), cup.BALL_RADIUS, **style))
    ax.plot([h], [y], marker="+", color=style.get("ec"), ms=9)


def dimension(ax, x, low, high, text):
    ax.annotate("", (x, low), (x, high), arrowprops={"arrowstyle": "<->", "lw": 1.1, "shrinkA": 0, "shrinkB": 0})
    ax.text(x + 0.1, (low + high) / 2, text, va="center", fontsize=9, bbox={"fc": "white", "ec": "none", "pad": 1})


SOLID = {"fc": "#6cb2a6", "ec": "#1d4d46", "lw": 1.2}
BALL = {"fc": "#cd784626", "ec": "#a14f1f", "lw": 1.6}


def cross_sections(before, after):
    fig, axes = plt.subplots(2, 1, figsize=(10, 11.6), sharex=True)
    for ax, model, name, ball in (
        (axes[0], before, "Before", REPORTED_REST),
        (axes[1], after, "After", after.rest),
    ):
        draw_section(ax, model, 0, 0.003, 2, **SOLID)
        ball_patch(ax, CUP_Z, ball, **BALL)
        ax.axhline(RIM_Y, color="grey", lw=0.8, ls=":")
        ax.text(-12.55, RIM_Y + 0.07, f"rim top y {RIM_Y:.2f}", fontsize=9, color="dimgrey")
        dimension(ax, CUP_Z + 0.35, ball - 2, RIM_Y, f"ball dips {RIM_Y - ball + 2:.2f} below rim")
        ax.set_title(f"{name}: ball centre y = {ball:.2f}", loc="left")
        ax.set_aspect("equal")
        ax.set_xlim(-12.7, -4.4)
        ax.set_ylim(-0.7, 4.85)
        ax.set_ylabel("y (up), studs")
    floor = min(
        p[:, 1].max()
        for p in section(after, 0, 0.003)
        if np.abs(p[:, 2] - CUP_Z).max() < 0.1 and p[:, 1].max() > 0.1
    )
    dimension(axes[1], CUP_Z - 1.45, floor, RIM_Y, f"{RIM_Y - floor:.2f}\ndeep")
    ball_patch(axes[1], CUP_Z, REPORTED_REST, fc="none", ec="#777777", lw=1, ls="--")
    axes[1].text(CUP_Z + 2.1, 3.65, f"dashed: today's ball (y {REPORTED_REST:.2f})", fontsize=9, color="#555555")
    axes[0].text(CUP_Z, -0.45, "hole", ha="center", fontsize=10)
    axes[1].set_xlabel("z (along the arm, pivot towards the right), studs")
    fig.suptitle("Side cross-section through the middle of the cup, 4 stud ball", y=0.995)
    fig.tight_layout()
    fig.savefig(IMAGES / "cross_section.png", dpi=130)
    plt.close(fig)


def figure_image(ax, image, title=None):
    ax.imshow(image)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    if title:
        ax.set_title(title, fontsize=11)


def depth_options(before, depths=(1.0, 1.2, 1.4)):
    """Today beside several depths, built into a temporary directory: two cuts and two views."""
    with tempfile.TemporaryDirectory() as scratch:
        options = [("Today", before, REPORTED_REST)]
        for depth in depths:
            with contextlib.redirect_stdout(io.StringIO()):
                path = cup.build(SOURCE, Path(scratch) / str(depth), depth, 0.30)
            model = Model(path)
            options.append((f"Depth {depth}", model, model.rest))

    fig, axes = plt.subplots(
        4, len(options), figsize=(19, 17.5), gridspec_kw={"height_ratios": [1, 1, 1.15, 1.15]}
    )
    above = np.array([0, 1.5, CUP_Z + 0.5])
    above = (above + [-10.0, 9.0, -9.5], above, (0, 1, 0), 640, 520, {"fov": 33})
    below = np.array([0, 0.2, CUP_Z + 0.3])
    below = (below + [-7.0, -11.0, -7.0], below, (0, 1, 0), 640, 520, {"fov": 38})
    for column, (name, model, ball) in enumerate(options):
        across, along, top, under = axes[:, column]

        draw_section(across, model, 2, CUP_Z + 0.003, 0, **SOLID)
        ball_patch(across, 0, ball, **BALL)
        across.set_xlim(-3.2, 3.2)
        across.set_title(
            f"{name}\nball centre y {ball:.2f}, dips {RIM_Y - ball + 2:.2f} below rim\n\n"
            "Cut across the arm",
            fontsize=11,
        )

        draw_section(along, model, 0, 0.003, 2, **SOLID)
        ball_patch(along, CUP_Z, ball, **BALL)
        along.set_xlim(CUP_Z - 3.2, CUP_Z + 4.4)
        along.set_title("Cut along the arm (pivot to the right)", fontsize=11)

        for ax in (across, along):
            ax.axhline(RIM_Y, color="grey", lw=0.8, ls=":")
            ax.set_ylim(-0.75, 4.75)
            ax.set_aspect("equal")

        figure_image(top, render(model, above, ball), "From above, loaded")
        light = (-0.6, -0.65, -0.2)
        figure_image(
            under,
            render(model, below, light=light, background=THROUGH),
            "From underneath (pink = background)",
        )
    fig.suptitle("Today and three depths, 4 stud ball", fontsize=15)
    fig.tight_layout(rect=(0, 0, 1, 0.975))
    fig.savefig(IMAGES / "depth_options.png", dpi=105)
    plt.close(fig)


def flush_comparison(depths=(1.0, 1.2, 1.4)):
    """The rim-wall and flush styles side by side at each depth."""
    columns = []
    for depth in depths:
        wall = "ArmatureDeepCup.obj" if depth == 1.0 else f"ArmatureDeepCup_{depth}.obj"
        columns.append((f"Depth {depth}: rim wall (previous)", Model(HERE / wall), False))
        flush = HERE / f"ArmatureDeepCup_{depth}_flush.obj"
        columns.append((f"Depth {depth}: flush (new)", Model(flush), True))

    fig, axes = plt.subplots(
        5, len(columns), figsize=(25, 19), gridspec_kw={"height_ratios": [1, 1, 1, 1.1, 1.1]}
    )
    target = np.array([0, 1.4, CUP_Z + 0.3])
    loaded = (target + [-10.0, 9.0, -9.5], target, (0, 1, 0), 620, 500, {"fov": 31})
    target = np.array([0, 0.4, CUP_Z + 0.4])
    empty = (target + [-8.0, 10.0, -8.0], target, (0, 1, 0), 620, 500, {"fov": 30})
    for n, (name, model, new) in enumerate(columns):
        across, along, close, with_ball, bare = axes[:, n]
        style = dict(SOLID, fc="#6cb2a6" if new else "#b4bcbc")

        draw_section(across, model, 2, CUP_Z + 0.003, 0, **style)
        ball_patch(across, 0, model.rest, **BALL)
        across.set_xlim(-3.2, 3.2)
        across.set_ylim(-0.75, 4.5)
        across.set_title(
            f"{name}\nball centre y {model.rest:.2f}\n\nCut across the arm",
            fontsize=12,
            fontweight="bold" if new else "normal",
        )

        draw_section(along, model, 0, 0.003, 2, **style)
        ball_patch(along, CUP_Z, model.rest, **BALL)
        along.set_xlim(CUP_Z - 3.2, CUP_Z + 4.2)
        along.set_ylim(-0.75, 4.5)
        along.set_title("Cut along the arm (pivot to the right)", fontsize=11)

        draw_section(close, model, 0, 0.003, 2, **style)
        close.set_xlim(CUP_Z + 1.1, CUP_Z + 3.3)
        close.set_ylim(-0.1, 1.55)
        close.set_title("Close-up: bowl meeting the arm's flat top", fontsize=11)
        if not new:
            close.annotate(
                "wall",
                (CUP_Z + 2.4, 1.05),
                (CUP_Z + 1.65, 1.35),
                arrowprops={"arrowstyle": "->"},
                fontsize=11,
            )

        for ax in (across, along, close):
            ax.axhline(RIM_Y, color="grey", lw=0.8, ls=":")
            ax.set_aspect("equal")

        figure_image(with_ball, render(model, loaded, model.rest), "Loaded")
        figure_image(bare, render(model, empty), "Empty")
    fig.suptitle("Rim wall (grey, previous) against flush (green, new), 4 stud ball", fontsize=16)
    fig.tight_layout(rect=(0, 0, 1, 0.975))
    fig.savefig(IMAGES / "flush_comparison.png", dpi=100)
    plt.close(fig)


def labelled_row(panels, path, notes=None):
    """Large panels side by side, each headed by its depth, with an optional line underneath."""
    w, h = panels[0][1].size
    gap, head, foot = 12, 78, 58 if notes else 0
    out = Image.new("RGB", (len(panels) * (w + gap) + gap, head + h + foot + gap), "white")
    draw = ImageDraw.Draw(out)
    for n, (label, image) in enumerate(panels):
        x = gap + n * (w + gap)
        draw.text((x + w / 2, head / 2), label, fill="black", font=font(44), anchor="mm")
        out.paste(image, (x, head))
        if notes:
            draw.text((x + w / 2, head + h + foot / 2), notes[n], fill="black", font=font(30), anchor="mm")
    out.save(path)


def dashed(draw, points, fill, width, dash=14, space=10):
    """A dashed line through a list of screen points."""
    travelled = 0.0
    for a, b in zip(points, points[1:]):
        a, b = np.array(a, float), np.array(b, float)
        length = np.linalg.norm(b - a)
        done = 0.0
        while done < length:
            phase = travelled % (dash + space)
            on = phase < dash
            step = min((dash if on else dash + space) - phase, length - done)
            step = max(step, 1e-3)
            if on:
                start, end = a + (b - a) * done / length, a + (b - a) * (done + step) / length
                draw.line([tuple(start), tuple(end)], fill=fill, width=width)
            done += step
            travelled += step


def flush_pictures(depths=(1.0, 1.2, 1.4)):
    """Large views of the flush cups: one picture for each kind of view."""
    out = IMAGES / "flush"
    out.mkdir(parents=True, exist_ok=True)
    models = [(f"Depth {d}", Model(HERE / f"ArmatureDeepCup_{d}_flush.obj")) for d in depths]

    # one camera for the empty and the loaded cup, with room above for the ball
    target = np.array([0.0, 1.25, CUP_Z + 0.25])
    eye = target + np.array([-8.0, 7.0, -5.6])
    close = (eye, target, (0, 1, 0), 960, 880, {"fov": 37})
    # A low lamp to the viewer's left shades the bowl in proportion to its slope.  The empty cup
    # has no cast shadow, whose edge inside the bowl would look like a crease; the loaded one has
    # a faint shadow to seat the ball.
    pale = np.array([0.93, 0.93, 0.92])
    lighting = {
        "light": (0.15, 0.50, -0.85),
        "shading": (0.30, 0.12, 0.70, 0.08),
        "background": pale,
    }
    for filename, loaded, darkness in (("empty_cup.png", False, 0.0), ("loaded_cup.png", True, 0.35)):
        panels = [
            (
                name,
                render(
                    model,
                    close,
                    model.rest if loaded else None,
                    shadow=(2400, 10, darkness),
                    **lighting,
                ),
            )
            for name, model in models
        ]
        labelled_row(panels, out / filename)

    # level with the rim, without perspective, so that heights compare directly
    width, height, span = 960, 760, 7.6
    middle = np.array([0.0, 1.75, CUP_Z + 0.35])
    side = (middle + np.array([-20.0, 0, 0]), middle, (0, 1, 0), width, height, {"span": span})
    arm_under = 0.448  # the underside of the arm where it reaches the cup
    panels, notes = [], []
    for name, model in models:
        image = render(
            model,
            side,
            model.rest,
            light=(-0.70, 0.05, -0.70),
            background=pale,
            shading=(0.42, 0.16, 0.50, 0.14),
            shadow=(1600, 14, 0.0),
        ).convert("RGB")
        draw = ImageDraw.Draw(image)
        if not panels:
            draw.text(
                (24, 24),
                "dashed curve: part of the ball hidden inside the cup",
                fill=(30, 30, 30),
                font=font(24),
            )
        scale = width / span

        def screen(z, y):
            return (width / 2 + (z - middle[2]) * scale, height / 2 - (y - middle[1]) * scale)

        # the part of the ball hidden inside the cup
        turn = np.linspace(0, 2 * np.pi, 400)
        circle = [
            (CUP_Z + cup.BALL_RADIUS * np.sin(a), model.rest + cup.BALL_RADIUS * np.cos(a))
            for a in turn
        ]
        hidden = [screen(z, y) for z, y in circle if y <= RIM_Y]
        dashed(draw, hidden, (255, 236, 214), 4)
        for y, text, above in ((RIM_Y, "rim", True), (arm_under, "underside of arm", False)):
            left, right = screen(CUP_Z - 3.7, y), screen(CUP_Z + 4.0, y)
            dashed(draw, [left, right], (40, 40, 40), 2)
            draw.text(
                (right[0] - 6, right[1] + (-8 if above else 8)),
                text,
                fill=(30, 30, 30),
                font=font(24),
                anchor="rb" if above else "rt",
            )
        lowest = model.p[:, :, 1][np.abs(model.p[:, :, 2] - CUP_Z) < 1.0].min()
        panels.append((name, image))
        notes.append(
            f"ball sits {RIM_Y - model.rest + 2:.1f} below rim,  cup hangs {arm_under - lowest:.2f} below arm"
        )
    labelled_row(panels, out / "side_view.png", notes)

    fig, axes = plt.subplots(1, len(models), figsize=(33, 8.9), sharey=True)
    for ax, (name, model) in zip(axes, models):
        draw_section(ax, model, 0, 0.003, 2, fc="#6cb2a6", ec="#12332e", lw=2)
        ball_patch(ax, CUP_Z, model.rest, fc="#cd784626", ec="#a14f1f", lw=3)
        ax.axhline(RIM_Y, color="grey", lw=1.4, ls=":")
        bottom = model.rest - cup.BALL_RADIUS
        ax.annotate(
            "",
            (CUP_Z, bottom),
            (CUP_Z, RIM_Y),
            arrowprops={"arrowstyle": "<->", "lw": 2, "shrinkA": 0, "shrinkB": 0},
        )
        ax.text(CUP_Z + 0.15, (bottom + RIM_Y) / 2, f"{RIM_Y - bottom:.1f}", va="center", fontsize=26)
        ax.annotate(
            "join with arm\n(pivot side)",
            (CUP_Z + 2.42, RIM_Y + 0.02),
            (CUP_Z + 3.25, 2.45),
            ha="center",
            fontsize=24,
            arrowprops={"arrowstyle": "->", "lw": 2},
        )
        ax.set_title(name, fontsize=40, pad=16)
        ax.set_xlim(CUP_Z - 3.1, CUP_Z + 4.2)
        ax.set_ylim(-0.75, 4.4)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
    fig.tight_layout(w_pad=1.5)
    fig.savefig(out / "section_along_arm.png", dpi=100, bbox_inches="tight", pad_inches=0.2)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--flush-only", action="store_true", help="only flush_comparison.png")
    parser.add_argument("--flush-pictures", action="store_true", help="only the images/flush set")
    args = parser.parse_args()
    IMAGES.mkdir(exist_ok=True)
    if args.flush_pictures:
        flush_pictures()
        print(f"images written to {IMAGES / 'flush'}")
        return
    if not args.flush_only:
        before, after = Model(SOURCE), Model(RESULT)
        cross_sections(before, after)
        depth_options(before)
        shaded_views(before, after)
    flush_comparison()
    print(f"images written to {IMAGES}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Close the hole in the catapult arm's cup and deepen the bowl.

Reads the original Studio export in original/ (never modified) and writes an OBJ, its MTL and
copies of the textures beside this script.  Standard library only; from the repository root:

    python3 assets/meshes/catapult-arm/build_cup.py                      # ArmatureDeepCup.obj
    python3 assets/meshes/catapult-arm/build_cup.py --depth 1.2          # ..._1.2.obj
    python3 assets/meshes/catapult-arm/build_cup.py --depth 1.4          # ..._1.4.obj
    python3 assets/meshes/catapult-arm/build_cup.py --flush              # ..._1.0_flush.obj
    python3 assets/meshes/catapult-arm/build_cup.py --depth 1.2 --flush  # ..._1.2_flush.obj
    python3 assets/meshes/catapult-arm/build_cup.py --depth 1.4 --flush  # ..._1.4_flush.obj

Usable depths are about 0.5 to 1.5.  There are two styles of bowl, each part of one sphere:

* rim wall (the default): the sphere runs from the floor to the foot of the old vertical wall
  inside the rim, which is kept.
* --flush: the wall is removed and the sphere runs from the floor to the inner top edge of the
  rim.  The only edge left is that one, where the bowl turns outwards onto the flat of the rim.

Both styles share the underside, which is built in one of two ways, chosen by depth:

* shallow (to about 1.0): only the underside band around the hole is replaced, inside the old
  outer underside.  The whole arm and the junction are untouched.
* deeper: the old outer underside would leave too thin a wall under the rim-wall style, so the
  whole underside of the cup is replaced by a second sphere, from the lower outer edge of the rim
  to the bottom.  The arm's keel runs into that sphere; the keel stays on its old planes up to
  where they meet.

The top and outside of the rim and the rest of the arm are left as they were.

"Local" coordinates are those of the Roblox MeshPart: OBJ coordinates minus the centre of the
bounding box.  Depth is measured from the top of the rim to the centre of the bowl floor.
"""

import argparse
import math
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "ArmatureDeepCup"
SOURCE = HERE / "original" / "Armature.obj"

BALL_RADIUS = 2.0
SEGMENTS = 32  # around the cup, as in the original
CUP_Z = -8.85  # approximate cup axis (x is 0)
HOLE_Y = 0.643  # local height of the hole's edge
RING_LIMIT = 1.935  # radius enclosing the underside band around the hole
# gradient of the unchanged outer underside, which the new underside continues
OUTER_SLOPE = (0.9051 - 0.4483) / (2.82 - 1.92)
GOOD_SHELL = 0.18  # thinnest wall (studs, vertical) accepted inside the old outer underside
MAX_DEPTH = 1.5
FLUSH_RINGS = 10  # bands of faces from the floor of a flush bowl to the rim, evenly angled

# planar UVs, in a plain area of the texture
UV_CENTRE = (0.50, 0.24)
UV_PER_STUD = 0.09
WIDE_UV_PER_STUD = 0.075  # the full underside is wider, and must stay in the same area


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(a):
    length = math.sqrt(dot(a, a))
    return (a[0] / length, a[1] / length, a[2] / length)


class Mesh:
    def __init__(self, path):
        self.text = path.read_bytes().decode("ascii")
        self.lines = self.text.split("\r\n")
        self.data = {"v": [], "vt": [], "vn": []}
        self.raw = {"v": [], "vt": [], "vn": []}
        self.faces = []
        for line in self.lines:
            parts = line.split()
            if not parts:
                continue
            if parts[0] in self.data:
                self.data[parts[0]].append(tuple(float(p) for p in parts[1:]))
                self.raw[parts[0]].append(line)
            elif parts[0] == "f":
                corners = [p.split("/") for p in parts[1:]]
                if len(corners) != 3 or any(len(set(c)) != 1 for c in corners):
                    sys.exit("expected triangles with matching v/vt/vn indices")
                self.faces.append(tuple(int(c[0]) - 1 for c in corners))
        v = self.data["v"]
        self.low = tuple(min(p[a] for p in v) for a in range(3))
        self.high = tuple(max(p[a] for p in v) for a in range(3))
        self.centre = tuple((self.low[a] + self.high[a]) / 2 for a in range(3))
        self.local = [sub(p, self.centre) for p in v]


def weld_key(p):
    return tuple(round(c, 4) for c in p)


def boundary_edges(positions, faces):
    """Directed edges which have no opposite partner, as pairs of welded positions."""
    edges = {}
    for face in faces:
        keys = [weld_key(positions[i]) for i in face]
        for a, b in ((0, 1), (1, 2), (2, 0)):
            edge = (keys[a], keys[b])
            if (edge[1], edge[0]) in edges:
                del edges[(edge[1], edge[0])]
            else:
                if edge in edges:
                    sys.exit("non-manifold edge")
                edges[edge] = (face[a], face[b])
    return edges


def select_cup_faces(mesh):
    """The dish and the underside band which both end at the edge of the hole."""
    at_hole = [
        i
        for face in mesh.faces
        for i in face
        if math.hypot(mesh.local[i][0], mesh.local[i][2] - CUP_Z) < 1.5
        and abs(mesh.local[i][1] - HOLE_Y) < 0.002
    ]
    hole = {weld_key(mesh.local[i]): mesh.local[i] for i in at_hole}
    if len(hole) != SEGMENTS:
        sys.exit(f"expected {SEGMENTS} vertices around the hole, found {len(hole)}")
    cx = sum(p[0] for p in hole.values()) / SEGMENTS
    cz = sum(p[2] for p in hole.values()) / SEGMENTS

    def radius(i):
        return math.hypot(mesh.local[i][0] - cx, mesh.local[i][2] - cz)

    top, under = [], []
    for n, face in enumerate(mesh.faces):
        p = [mesh.local[i] for i in face]
        if not any(weld_key(q) in hole for q in p):
            continue
        up = cross(sub(p[1], p[0]), sub(p[2], p[0]))[1]
        if up > 0:
            top.append(n)
        elif max(radius(i) for i in face) <= RING_LIMIT:
            under.append(n)
    if len(top) != 2 * SEGMENTS or len(under) != 2 * SEGMENTS:
        sys.exit(f"unexpected cup topology: {len(top)} dish and {len(under)} underside faces")
    return (cx, cz), top, under


def select_rim_wall(mesh, centre, edge_r):
    """The vertical faces inside the rim."""
    wall = []
    for n, face in enumerate(mesh.faces):
        p = [mesh.local[i] for i in face]
        radii = [math.hypot(q[0] - centre[0], q[2] - centre[1]) for q in p]
        if all(abs(r - edge_r) < 0.005 for r in radii):
            if abs(unit(cross(sub(p[1], p[0]), sub(p[2], p[0])))[1]) < 0.1:
                wall.append(n)
    if len(wall) != 2 * SEGMENTS:
        sys.exit(f"unexpected cup topology: {len(wall)} rim wall faces")
    return wall


def ring_by_segment(mesh, centre, indices):
    """Order a boundary ring by angle: segment k is at -180 + k * 11.25 degrees."""
    ring = {}
    for i in indices:
        x, z = mesh.local[i][0] - centre[0], mesh.local[i][2] - centre[1]
        k = round((math.degrees(math.atan2(x, z)) + 180) / (360 / SEGMENTS)) % SEGMENTS
        ring[k] = i
    if len(ring) != SEGMENTS:
        sys.exit("boundary ring does not cover every segment")
    return [ring[k] for k in range(SEGMENTS)]


def sphere(sag, radius):
    """Radius of the sphere which rises by `sag` from its lowest point out to `radius`."""
    return (radius**2 + sag**2) / (2 * sag)


def cap(bottom, size, limit=math.inf):
    """Height and gradient, as functions of radius, of the lower part of a sphere.

    The gradient stops growing at `limit`, for old vertices which sit a hair outside it.
    """

    def profile(r):
        root = math.sqrt(size**2 - r * r)
        edge = min(r, limit)
        return bottom + size - root, edge / math.sqrt(size**2 - edge * edge)

    return profile


def band_profile(floor, thickness, ring_r, ring_y):
    """A rounded bottom which leaves the old ring at the gradient of the outer underside."""
    bottom = floor - thickness
    drop = ring_y - bottom
    if drop <= 0:
        sys.exit("depth is too shallow for this shell thickness")
    end = min(OUTER_SLOPE * ring_r, 4 * drop)
    u = 2 * drop - end / 2
    w = drop - u

    def under(r):
        x = r / ring_r
        return bottom + u * x**2 + w * x**4, (2 * u * x + 4 * w * x**3) / ring_r

    return under


def thinnest(top, under, radius):
    return min(top(radius * n / 200)[0] - under(radius * n / 200)[0] for n in range(201))


class Builder:
    def __init__(self, mesh, centre):
        self.mesh = mesh
        self.centre = centre
        self.raw = {k: list(v) for k, v in mesh.raw.items()}
        self.local = list(mesh.local)
        self.faces = []
        self.normals = {}

    def add(self, position_line, local, uv, normal):
        self.raw["v"].append(position_line)
        self.raw["vt"].append(f"vt {uv[0]:.6f} {uv[1]:.6f}")
        self.raw["vn"].append(f"vn {normal[0]:.6f} {normal[1]:.6f} {normal[2]:.6f}")
        self.local.append(local)
        index = len(self.local) - 1
        self.normals[index] = normal
        return index

    def point(self, local):
        """The OBJ line for a new position, and the position as that line records it."""
        world = [c + o for c, o in zip(local, self.mesh.centre)]
        line = "v {:.6g} {:.6g} {:.6g} ".format(*world)
        return line, tuple(float(s) - o for s, o in zip(line.split()[1:], self.mesh.centre))

    def old_point(self, index):
        """The very text of an old vertex, so that the seam stays closed."""
        return self.raw["v"][index], self.mesh.local[index]

    def copy(self, index):
        """An old vertex with its texture position and normal, exactly as before."""
        for kind in self.raw:
            self.raw[kind].append(self.mesh.raw[kind][index])
        self.local.append(self.mesh.local[index])
        self.normals[len(self.local) - 1] = self.mesh.data["vn"][index]
        return len(self.local) - 1

    def planar_uv(self, position, facing, scale=UV_PER_STUD):
        dx, dz = position[0] - self.centre[0], position[2] - self.centre[1]
        return (UV_CENTRE[0] + dx * scale, UV_CENTRE[1] - facing * dz * scale)

    def vertex(self, x, y, z, slope, angle, facing, boundary=None):
        """facing is +1 for the top surface and -1 for the underside."""
        uv = self.planar_uv((x, y, z), facing)
        normal = unit(
            (-facing * slope * math.sin(angle), facing, -facing * slope * math.cos(angle))
        )
        line, local = self.point((x, y, z)) if boundary is None else self.old_point(boundary)
        return self.add(line, local, uv, normal)

    def triangle(self, a, b, c):
        p = [self.local[i] for i in (a, b, c)]
        face = cross(sub(p[1], p[0]), sub(p[2], p[0]))
        outward = [sum(self.normals[i][k] for i in (a, b, c)) for k in range(3)]
        self.faces.append((a, b, c) if dot(face, outward) > 0 else (a, c, b))

    def surface(self, profile, radii, boundary, facing):
        """A surface of revolution from a central vertex out to an existing ring."""
        cx, cz = self.centre
        y, _ = profile(0)
        pole = self.vertex(cx, y, cz, 0, 0, facing)
        previous = None
        for step, r in enumerate(radii + [None]):
            ring = []
            for k in range(SEGMENTS):
                angle = math.radians(-180 + k * 360 / SEGMENTS)
                if r is None:
                    p = self.mesh.local[boundary[k]]
                    edge_r = math.hypot(p[0] - cx, p[2] - cz)
                    _, slope = profile(edge_r)
                    ring.append(self.vertex(p[0], p[1], p[2], slope, angle, facing, boundary[k]))
                else:
                    height, slope = profile(r)
                    x, z = cx + r * math.sin(angle), cz + r * math.cos(angle)
                    ring.append(self.vertex(x, height, z, slope, angle, facing))
            for k in range(SEGMENTS):
                j = (k + 1) % SEGMENTS
                if previous is None:
                    self.triangle(pole, ring[k], ring[j])
                else:
                    self.triangle(previous[k], ring[k], ring[j])
                    self.triangle(previous[k], ring[j], previous[j])
            previous = ring


class Plane:
    """One old face of the arm's keel, extended: height, texture and shading across it."""

    def __init__(self, mesh, face):
        self.face = face
        self.corners = [mesh.local[i] for i in face]
        self.uvs = [mesh.data["vt"][i] for i in face]
        self.normals = [mesh.data["vn"][i] for i in face]

    def weights(self, x, z):
        (ax, _, az), (bx, _, bz), (cx, _, cz) = self.corners
        area = (bx - ax) * (cz - az) - (cx - ax) * (bz - az)
        s = ((x - ax) * (cz - az) - (cx - ax) * (z - az)) / area
        t = ((bx - ax) * (z - az) - (x - ax) * (bz - az)) / area
        return (1 - s - t, s, t)

    def blend(self, values, x, z):
        w = self.weights(x, z)
        return tuple(sum(w[n] * values[n][k] for n in range(3)) for k in range(len(values[0])))

    def height(self, x, z):
        return self.blend(self.corners, x, z)[1]


def bisect(function, low, high):
    """The root of a function which is negative at `low` and positive at `high`."""
    if not function(low) < 0 < function(high):
        sys.exit("the keel does not meet the underside where expected")
    for _ in range(60):
        mid = (low + high) / 2
        low, high = (mid, high) if function(mid) < 0 else (low, mid)
    return (low + high) / 2


class FullUnderside:
    """A sphere from the lower outer edge of the rim to the bottom, joined to the arm's keel."""

    def __init__(self, mesh, centre, floor, thickness):
        self.mesh, self.centre = mesh, centre
        cx, cz = centre
        local = mesh.local

        def radius(i):
            return math.hypot(local[i][0] - cx, local[i][2] - cz)

        def angle(i):
            return math.degrees(math.atan2(local[i][0] - cx, local[i][2] - cz))

        self.radius, self.angle = radius, angle
        downward = []
        for n, face in enumerate(mesh.faces):
            p = [local[i] for i in face]
            normal = unit(cross(sub(p[1], p[0]), sub(p[2], p[0])))
            if normal[1] < -0.3:
                downward.append(n)
        self.cup_faces = [n for n in downward if max(map(radius, mesh.faces[n])) < 2.93]

        # the two old faces on each side of the keel which reach the cup
        self.steep, self.flat, self.steep_faces, self.flat_faces = {}, {}, [], []
        self.far, self.neck, self.middle, self.tail = {}, {}, {}, {}
        for n in downward:
            face = mesh.faces[n]
            distant = [i for i in face if radius(i) > 10]
            middle = [i for i in face if abs(local[i][0]) < 0.002 and radius(i) < 2.5]
            if len(distant) != 1 or len(middle) != 1:
                continue
            other = next(i for i in face if i not in distant + middle)
            side = 1 if local[distant[0]][0] > 0 else -1
            if abs(local[other][0]) < 0.002:
                self.flat[side] = Plane(mesh, face)
                self.flat_faces.append(n)
                self.tail[side] = other
            else:
                self.steep[side] = Plane(mesh, face)
                self.steep_faces.append(n)
                self.far[side], self.neck[side] = distant[0], other
                self.middle[side] = middle[0]
        if len(self.steep_faces) != 2 or len(self.flat_faces) != 2:
            sys.exit("could not find the keel faces")

        # the lower outer edge of the rim, which the new sphere starts from
        edge = {}
        for n in self.cup_faces:
            for i in mesh.faces[n]:
                if radius(i) > 2.75 and abs(local[i][1] - 0.905) < 0.02:
                    edge[weld_key(local[i])] = i
        self.edge = list(edge.values())
        ring = [i for i in self.edge if abs(angle(i)) > 20]
        self.outer_r = sum(map(radius, ring)) / len(ring)
        outer_y = sum(local[i][1] for i in ring) / len(ring)
        self.bottom = floor - thickness
        self.size = sphere(outer_y - self.bottom, self.outer_r)
        self.profile = cap(self.bottom, self.size)

        # the three edge points where each side of the rim turns into the arm
        self.fillet = {
            side: sorted(
                (i for i in self.edge if abs(angle(i)) < 20 and local[i][0] * side > 0),
                key=lambda i: abs(angle(i)),
            )
            for side in (1, -1)
        }
        if any(len(f) != 3 for f in self.fillet.values()):
            sys.exit("unexpected shape where the rim meets the arm")

        # does the join with the keel reach past the point where the flat faces begin?
        middle = local[self.middle[1]]
        self.start = self.crossing(1, 0)
        if abs(self.start[2] - middle[2]) < 0.05:
            self.start, self.start_is_old = middle, True
        else:
            self.start_is_old = False
        self.cuts_flat = self.start[2] > middle[2]
        self.removed = self.cup_faces + self.steep_faces
        if self.cuts_flat:
            self.removed += self.flat_faces

    def height(self, x, z):
        return self.profile(math.hypot(x - self.centre[0], z - self.centre[1]))[0]

    def keel(self, side, x, z):
        return max(self.steep[side].height(x, z), self.flat[side].height(x, z))

    def crossing(self, side, x):
        """The point of the join at distance x from the keel's centre line."""
        cz = self.centre[1]
        z = bisect(lambda z: self.height(x, z) - self.keel(side, x, z), cz + 1, cz + 3.2)
        return (x, self.keel(side, x, z), z)

    def sphere_normal(self, p):
        centre = (self.centre[0], self.bottom + self.size, self.centre[1])
        return unit(sub(p, centre))

    def build(self, builder):
        mesh, local = self.mesh, self.mesh.local
        cx, cz = self.centre
        if self.start_is_old:
            start = builder.old_point(self.middle[1])
        else:
            start = builder.point(self.start)

        # points along the join, from the centre line out to the middle of each fillet
        joins = {}
        for side in (1, -1):
            reach = local[self.fillet[side][1]][0]
            joins[side] = [
                builder.point(self.crossing(side, reach * f)) for f in (0.2, 0.4, 0.6, 0.8)
            ]

        # The sphere: its outline is the join, the fillets and the old edge of the rim.  It keeps
        # its own normals right up to the join, so the keel meets it at a crisp line.
        outline = []
        for i in self.edge:
            if abs(self.angle(i)) > 12.4:
                outline.append((builder.old_point(i), self.sphere_normal(local[i])))
        for at in joins[1] + joins[-1] + [start]:
            outline.append((at, self.sphere_normal(at[1])))
        outline.sort(key=lambda o: math.atan2(o[0][1][0] - cx, o[0][1][2] - cz) % (2 * math.pi))

        def add(at, normal):
            uv = builder.planar_uv(at[1], -1, WIDE_UV_PER_STUD)
            return builder.add(at[0], at[1], uv, normal)

        pole = (cx, self.bottom, cz)
        pole = add(builder.point(pole), (0.0, -1.0, 0.0))
        previous = None
        for fraction in (0.11, 0.23, 0.35, 0.48, 0.61, 0.74, 0.87, 1):
            ring = []
            for at, normal in outline:
                if fraction == 1:
                    ring.append(add(at, normal))
                    continue
                x = cx + fraction * (at[1][0] - cx)
                z = cz + fraction * (at[1][2] - cz)
                new = builder.point((x, self.height(x, z), z))
                ring.append(add(new, self.sphere_normal(new[1])))
            for k in range(len(ring)):
                j = (k + 1) % len(ring)
                if previous is None:
                    builder.triangle(pole, ring[k], ring[j])
                else:
                    builder.triangle(previous[k], ring[k], ring[j])
                    builder.triangle(previous[k], ring[j], previous[j])
            previous = ring

        # the keel, on its old planes, from the join back to the untouched arm
        for side in (1, -1):
            steep, flat = self.steep[side], self.flat[side]

            def on(plane, at):
                p = at[1]
                u, v = plane.blend(plane.uvs, p[0], p[2])
                # carried past the old face, v would wrap onto the trim at the top
                uv = (u, max(v, min(corner[1] for corner in plane.uvs)))
                normal = unit(plane.blend(plane.normals, p[0], p[2]))
                return builder.add(at[0], p, uv, normal)

            far = builder.copy(self.far[side])
            corner = builder.copy(self.neck[side])  # where the arm's side edge meets the rim
            fillet = on(steep, builder.old_point(self.fillet[side][1]))
            join = [on(steep, at) for at in reversed(joins[side])]
            builder.triangle(corner, fillet, join[0])
            # any gap between the join's inner end and the diagonal of the old faces is
            # under 0.01 studs, so that end serves for both
            inner = builder.copy(self.middle[side]) if self.start_is_old else on(steep, start)
            chain = [corner, *join, inner]
            if not self.cuts_flat and not self.start_is_old:
                chain.append(builder.copy(self.middle[side]))
            for a, b in zip(chain, chain[1:]):
                builder.triangle(far, a, b)
            if self.cuts_flat:
                builder.triangle(far, on(flat, start), builder.copy(self.tail[side]))


def point_triangle_distance(p, a, b, c):
    ab, ac, ap = sub(b, a), sub(c, a), sub(p, a)
    d1, d2 = dot(ab, ap), dot(ac, ap)
    if d1 <= 0 and d2 <= 0:
        return math.dist(p, a)
    bp = sub(p, b)
    d3, d4 = dot(ab, bp), dot(ac, bp)
    if d3 >= 0 and d4 <= d3:
        return math.dist(p, b)
    vc = d1 * d4 - d3 * d2
    if vc <= 0 and d1 >= 0 and d3 <= 0:
        t = d1 / (d1 - d3)
        return math.dist(p, tuple(a[k] + t * ab[k] for k in range(3)))
    cp = sub(p, c)
    d5, d6 = dot(ab, cp), dot(ac, cp)
    if d6 >= 0 and d5 <= d6:
        return math.dist(p, c)
    vb = d5 * d2 - d1 * d6
    if vb <= 0 and d2 >= 0 and d6 <= 0:
        t = d2 / (d2 - d6)
        return math.dist(p, tuple(a[k] + t * ac[k] for k in range(3)))
    va = d3 * d6 - d5 * d4
    if va <= 0 and d4 - d3 >= 0 and d5 - d6 >= 0:
        t = (d4 - d3) / (d4 - d3 + d5 - d6)
        return math.dist(p, tuple(b[k] + t * (c[k] - b[k]) for k in range(3)))
    denom = va + vb + vc
    s, t = vb / denom, vc / denom
    return math.dist(p, tuple(a[k] + s * ab[k] + t * ac[k] for k in range(3)))


def resting_height(local, faces, centre):
    """Lowest height at which a ball on the cup's axis clears the visual mesh (bisection)."""
    cx, cz = centre
    near = [
        [local[i] for i in f]
        for f in faces
        if min(math.hypot(local[i][0] - cx, local[i][2] - cz) for i in f) < 3.5
    ]
    low, high = 0.5, 6.0
    for _ in range(40):
        mid = (low + high) / 2
        clear = all(point_triangle_distance((cx, mid, cz), *t) >= BALL_RADIUS for t in near)
        low, high = (low, mid) if clear else (mid, high)
    return high


def build(source, out_dir, depth, thickness, flush=False):
    if depth > MAX_DEPTH + 1e-9:
        sys.exit(f"depths beyond {MAX_DEPTH} have not been designed for")
    mesh = Mesh(source)
    centre, top_faces, under_faces = select_cup_faces(mesh)

    # the two rings left open by removing the dish and the band under it
    band = set(top_faces) | set(under_faces)
    open_edges = boundary_edges(mesh.local, [f for n, f in enumerate(mesh.faces) if n not in band])
    if len(open_edges) != 2 * SEGMENTS:
        sys.exit(f"expected two open rings, found {len(open_edges)} open edges")
    ends = [i for pair in open_edges.values() for i in pair]
    upper = ring_by_segment(mesh, centre, [i for i in ends if mesh.local[i][1] > HOLE_Y])
    lower = ring_by_segment(mesh, centre, [i for i in ends if mesh.local[i][1] < HOLE_Y])

    def mean_ring(ring):
        r = [math.hypot(mesh.local[i][0] - centre[0], mesh.local[i][2] - centre[1]) for i in ring]
        return sum(r) / len(r), sum(mesh.local[i][1] for i in ring) / len(ring)

    edge_r, edge_y = mean_ring(upper)
    ring_r, ring_y = mean_ring(lower)
    rim_y = max(
        p[1] for p in mesh.local if math.hypot(p[0] - centre[0], p[2] - centre[1]) < edge_r + 0.01
    )

    floor = rim_y - depth
    if floor >= edge_y:
        sys.exit(f"depth must exceed {rim_y - edge_y:.2f}, the height of the rim wall")
    top_size = sphere(edge_y - floor, edge_r)
    top = cap(floor, top_size, edge_r)

    # keep the old outer underside if that leaves a good wall, otherwise replace all of it
    under = band_profile(floor, thickness, ring_r, ring_y)
    if thinnest(top, under, ring_r) >= GOOD_SHELL:
        full = None
        removed = band
        shell = thinnest(top, under, ring_r)
        lowest = min(under(ring_r * n / 200)[0] for n in range(201))
    else:
        full = FullUnderside(mesh, centre, floor, thickness)
        removed = set(top_faces) | set(full.removed)
        shell = thinnest(top, full.profile, edge_r)
        lowest = full.bottom

    # The choice of underside above is the same for both styles; a flush bowl then swaps the dish.
    radii = [edge_r * n for n in (0.12, 0.25, 0.39, 0.54, 0.69, 0.84)]
    if flush:
        removed = set(removed) | set(select_rim_wall(mesh, centre, edge_r))
        top_size = sphere(rim_y - floor, edge_r)
        top = cap(floor, top_size, edge_r)
        reach = math.asin(edge_r / top_size)
        radii = [top_size * math.sin(reach * n / FLUSH_RINGS) for n in range(1, FLUSH_RINGS)]
        if full:
            shell = thinnest(top, full.profile, edge_r)
        else:
            shell = thinnest(top, under, ring_r)
    kept = [f for n, f in enumerate(mesh.faces) if n not in removed]
    if flush:
        # the bowl now starts from the inner edge of the flat top of the rim
        upper = ring_by_segment(
            mesh,
            centre,
            [
                i
                for pair in boundary_edges(mesh.local, kept).values()
                for i in pair
                if mesh.local[i][1] > edge_y + 0.1
                and math.hypot(mesh.local[i][0] - centre[0], mesh.local[i][2] - centre[1])
                < edge_r + 0.01
            ],
        )

    builder = Builder(mesh, centre)
    builder.surface(top, radii, upper, 1)
    if full:
        full.build(builder)
    else:
        builder.surface(under, [ring_r * n for n in (0.22, 0.44, 0.64, 0.83)], lower, -1)

    # drop the vertices which only the removed faces used, keeping the others in order
    faces = kept + builder.faces
    used = sorted({i for f in faces for i in f})
    renumber = {old: new for new, old in enumerate(used)}
    faces = [tuple(renumber[i] for i in f) for f in faces]
    local = [builder.local[i] for i in used]
    raw = {k: [builder.raw[k][i] for i in used] for k in builder.raw}

    if boundary_edges(local, faces):
        sys.exit("result is not watertight")
    low = tuple(min(p[a] for p in local) + mesh.centre[a] for a in range(3))
    high = tuple(max(p[a] for p in local) + mesh.centre[a] for a in range(3))
    if any(abs(low[a] - mesh.low[a]) > 1e-6 or abs(high[a] - mesh.high[a]) > 1e-6 for a in range(3)):
        sys.exit(f"bounding box changed: {low} {high}")

    header = mesh.lines[: next(n for n, s in enumerate(mesh.lines) if s.startswith("v "))]
    name = NAME if abs(depth - 1) < 1e-9 else f"{NAME}_{depth:g}"
    if flush:
        label = f"{depth:g}"
        name = f"{NAME}_{label if '.' in label else label + '.0'}_flush"
    header = [s.replace("mtllib Armature.mtl", f"mtllib {name}.mtl") for s in header]
    out = list(header)
    # keep the original order of the sections and the lines between them
    emitted = set()
    for line in mesh.lines[len(header) :]:
        kind = line.split(" ", 1)[0]
        if kind in raw or kind == "f":
            if kind not in emitted:
                emitted.add(kind)
                if kind == "f":
                    out += ["f " + " ".join(f"{i + 1}/{i + 1}/{i + 1}" for i in f) + " " for f in faces]
                else:
                    out += raw[kind]
        else:
            out.append(line)

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{name}.obj").write_bytes("\r\n".join(out).encode("ascii"))
    shutil.copyfile(source.with_suffix(".mtl"), out_dir / f"{name}.mtl")
    for texture in sorted(source.parent.glob("Armature1_*.png")):
        shutil.copyfile(texture, out_dir / texture.name)

    rest = resting_height(local, faces, centre)
    old_rest = resting_height(mesh.local, mesh.faces, centre)
    size = [high[a] - low[a] for a in range(3)]
    print(f"wrote {out_dir / (name + '.obj')}")
    print(f"style              {'flush to the rim top' if flush else 'rim wall kept'}")
    print(f"underside          {'whole cup replaced' if full else 'inside the old outer underside'}")
    print(f"triangles          {len(mesh.faces)} -> {len(faces)}")
    print(f"vertices           {len(mesh.local)} -> {len(local)}")
    print(f"cup axis (local)   x {centre[0]:.4f}, z {centre[1]:.4f}")
    print(f"rim top            y {rim_y:.4f}")
    print(f"bowl floor         y {rim_y - depth:.4f}  ({depth:.2f} below the rim)")
    print(f"underside lowest   y {lowest:.4f}")
    print(f"thinnest wall      {shell:.3f}")
    print(f"bowl sphere        radius {top_size:.3f}")
    where = "rim " if flush else "wall"
    print(f"slope at the {where}  {math.degrees(math.asin(edge_r / top_size)):.1f} degrees")
    if full:
        print(f"underside sphere   radius {full.size:.3f}, flat keel faces cut: {full.cuts_flat}")
    print(f"ball centre rests  y {rest:.4f}  (original visual mesh {old_rest:.4f})")
    print("bounding box       unchanged: " + " x ".join(f"{s:.4f}" for s in size))
    return out_dir / f"{name}.obj"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--depth", type=float, default=1.0, help="rim top to bowl floor, studs")
    parser.add_argument("--thickness", type=float, default=0.30, help="wall under the floor")
    parser.add_argument("--flush", action="store_true", help="curve right up to the rim top")
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    if args.out.resolve() == args.source.resolve().parent:
        sys.exit("refusing to write into the source directory")
    build(args.source, args.out, args.depth, args.thickness, args.flush)


if __name__ == "__main__":
    main()

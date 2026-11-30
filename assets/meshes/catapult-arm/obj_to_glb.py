#!/usr/bin/env python3
"""Convert an arm variant from OBJ to GLB, the form Roblox's upload API accepts.

    python3 obj_to_glb.py ArmatureDeepCup_1.2_flush.obj

Writes the GLB beside the OBJ.  The mesh is centred on its bounding box, as Roblox centres a
MeshPart, and given a half turn about the vertical axis to cancel the one Studio's 3D Importer
applies.  Textures are left out: the arm in the game keeps its SurfaceAppearance, which uses the
same UVs.  Needs only the standard library.
"""

import json
import struct
import sys
from pathlib import Path


def read_obj(path):
    positions, uvs, normals, triangles = [], [], [], []
    for line in path.read_text().splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "v":
            positions.append(tuple(map(float, parts[1:4])))
        elif parts[0] == "vt":
            uvs.append(tuple(map(float, parts[1:3])))
        elif parts[0] == "vn":
            normals.append(tuple(map(float, parts[1:4])))
        elif parts[0] == "f":
            corners = [tuple(int(i) - 1 for i in part.split("/")) for part in parts[1:]]
            for second, third in zip(corners[1:], corners[2:]):
                triangles.append((corners[0], second, third))
    return positions, uvs, normals, triangles


def convert(source):
    positions, uvs, normals, triangles = read_obj(source)

    used = [positions[corner[0]] for triangle in triangles for corner in triangle]
    low = [min(p[axis] for p in used) for axis in range(3)]
    high = [max(p[axis] for p in used) for axis in range(3)]
    centre = [(low[axis] + high[axis]) / 2 for axis in range(3)]

    vertices, indices = {}, []
    for triangle in triangles:
        for corner in triangle:
            indices.append(vertices.setdefault(corner, len(vertices)))
    if len(vertices) > 65535:
        sys.exit("too many vertices for 16 bit indices")

    points, normal_data, uv_data = [], [], []
    for position, uv, normal in vertices:
        px, py, pz = (positions[position][axis] - centre[axis] for axis in range(3))
        points.append((-px, py, -pz))
        x, y, z = normals[normal]
        length = (x * x + y * y + z * z) ** 0.5
        normal_data.append((-x / length, y / length, -z / length))
        # glTF measures V from the top of the image, OBJ from the bottom
        uv_data.append((uvs[uv][0], 1 - uvs[uv][1]))

    blocks = [
        (b"".join(struct.pack("<3f", *p) for p in points), 34962),
        (b"".join(struct.pack("<3f", *n) for n in normal_data), 34962),
        (b"".join(struct.pack("<2f", *t) for t in uv_data), 34962),
        (struct.pack(f"<{len(indices)}H", *indices), 34963),
    ]
    binary, views = b"", []
    for data, target in blocks:
        views.append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(data), "target": target})
        binary += data + b"\0" * (-len(data) % 4)

    count = len(vertices)
    # the bounds must match the stored single precision values
    stored = [struct.unpack("<3f", struct.pack("<3f", *p)) for p in points]
    document = {
        "asset": {"version": "2.0", "generator": "obj_to_glb.py"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "Armature"}],
        "materials": [{"name": "Armature1Mtl"}],
        "meshes": [
            {
                "name": "Armature",
                "primitives": [
                    {"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2}, "indices": 3, "material": 0}
                ],
            }
        ],
        "buffers": [{"byteLength": len(binary)}],
        "bufferViews": views,
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,
                "count": count,
                "type": "VEC3",
                "min": [min(p[axis] for p in stored) for axis in range(3)],
                "max": [max(p[axis] for p in stored) for axis in range(3)],
            },
            {"bufferView": 1, "componentType": 5126, "count": count, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": count, "type": "VEC2"},
            {"bufferView": 3, "componentType": 5123, "count": len(indices), "type": "SCALAR"},
        ],
    }
    text = json.dumps(document, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)

    length = 12 + 8 + len(text) + 8 + len(binary)
    target = source.with_suffix(".glb")
    target.write_bytes(
        struct.pack("<4sII", b"glTF", 2, length)
        + struct.pack("<I4s", len(text), b"JSON")
        + text
        + struct.pack("<I4s", len(binary), b"BIN\0")
        + binary
    )
    size = [high[axis] - low[axis] for axis in range(3)]
    print(f"wrote {target.name}: {len(indices) // 3} triangles, {count} vertices")
    print("size " + ", ".join(f"{s:.4f}" for s in size))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    convert(Path(sys.argv[1]))

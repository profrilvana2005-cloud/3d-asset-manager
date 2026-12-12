"""
generate_samples.py - Creates test 3D assets for the "500 uncategorised uploads" challenge.

Every file gets a meaningless name (asset_0001.glb ...) so the system must work
out the category from what is INSIDE the file (part names, shape, colours).

Usage:
    python scripts/generate_samples.py --count 500
Output: sample_assets/  (GLB files, plus some OBJ+MTL files)
"""
import os
import random
import argparse
import numpy as np
import trimesh
from trimesh.visual.material import PBRMaterial
from trimesh.visual import TextureVisuals

PALETTE = {
    "red": [200, 30, 30], "blue": [30, 80, 210], "green": [40, 160, 60],
    "yellow": [235, 210, 40], "orange": [240, 130, 20], "purple": [130, 50, 170],
    "white": [240, 240, 240], "black": [25, 25, 25], "grey": [128, 128, 128],
    "brown": [120, 75, 35], "pink": [240, 120, 180],
}


def paint(mesh, rgb, name):
    mesh.visual = TextureVisuals(material=PBRMaterial(name=name, baseColorFactor=list(rgb) + [255],
                                                      metallicFactor=0.1, roughnessFactor=0.7))
    return mesh


def T(x=0, y=0, z=0):
    return trimesh.transformations.translation_matrix([x, y, z])


def R(axis, deg):
    v = {"x": [1, 0, 0], "y": [0, 1, 0], "z": [0, 0, 1]}[axis]
    return trimesh.transformations.rotation_matrix(np.radians(deg), v)


def detail(mesh, high):
    """Subdivide to make a high-poly version."""
    if high:
        while len(mesh.faces) < 12000:
            mesh = mesh.subdivide()
    return mesh


def car(c, high):
    s = trimesh.Scene()
    secs = 96 if high else 10
    body = paint(detail(trimesh.creation.box([4, 1, 1.8]), high), c, "CarPaint")
    cabin = paint(detail(trimesh.creation.box([2.2, 0.8, 1.6]), high), c, "CarPaint")
    glass = paint(trimesh.creation.box([0.1, 0.6, 1.5]), PALETTE["grey"], "Glass")
    s.add_geometry(body, node_name="Body", geom_name="Body", transform=T(0, 0.8, 0))
    s.add_geometry(cabin, node_name="Cabin", geom_name="Cabin", transform=T(-0.3, 1.7, 0))
    s.add_geometry(glass, node_name="Windshield", geom_name="Windshield", transform=T(0.85, 1.7, 0))
    wheel = paint(trimesh.creation.cylinder(radius=0.45, height=0.35, sections=secs), PALETTE["black"], "Tyre")
    for n, (x, z) in {"Wheel_FL": (1.3, 0.95), "Wheel_FR": (1.3, -0.95),
                      "Wheel_RL": (-1.3, 0.95), "Wheel_RR": (-1.3, -0.95)}.items():
        s.add_geometry(wheel.copy(), node_name=n, geom_name=n, transform=T(x, 0.45, z) @ R("x", 90))
    return s


def truck(c, high):
    s = car(c, high)
    box = paint(detail(trimesh.creation.box([3, 2, 2]), high), PALETTE["white"], "Cargo")
    s.add_geometry(box, node_name="Cargo_Box_Truck", geom_name="Cargo", transform=T(-2.8, 1.6, 0))
    return s


def plane(c, high):
    s = trimesh.Scene()
    secs = 96 if high else 8
    s.add_geometry(paint(trimesh.creation.capsule(height=5, radius=0.5, count=[secs, secs]), c, "Paint"),
                   node_name="Fuselage", geom_name="Fuselage", transform=R("y", 90))
    s.add_geometry(paint(detail(trimesh.creation.box([1.2, 0.1, 7]), high), c, "Paint"),
                   node_name="Wing", geom_name="Wing", transform=T(0.3, 0, 0))
    s.add_geometry(paint(trimesh.creation.box([0.8, 0.08, 2.4]), c, "Paint"),
                   node_name="Tail_Wing", geom_name="TailWing", transform=T(-2.8, 0.2, 0))
    s.add_geometry(paint(trimesh.creation.box([0.1, 1.4, 0.2]), PALETTE["grey"], "Metal"),
                   node_name="Propeller", geom_name="Propeller", transform=T(3.05, 0, 0))
    return s


def tree(c, high):
    s = trimesh.Scene()
    secs = 64 if high else 6
    s.add_geometry(paint(trimesh.creation.cylinder(radius=0.25, height=2, sections=secs), PALETTE["brown"], "Bark"),
                   node_name="Trunk", geom_name="Trunk", transform=T(0, 1, 0) @ R("x", 90))
    leaves = trimesh.creation.icosphere(subdivisions=4 if high else 1, radius=1.3)
    s.add_geometry(paint(leaves, c, "Leaves"), node_name="Leaves", geom_name="Leaves", transform=T(0, 2.8, 0))
    return s


def rock(c, high):
    s = trimesh.Scene()
    m = trimesh.creation.icosphere(subdivisions=5 if high else 1, radius=1)
    m.vertices *= np.random.uniform(0.7, 1.2, size=(len(m.vertices), 1))
    m.vertices[:, 1] *= 0.6
    s.add_geometry(paint(m, c, "Stone"), node_name="Rock", geom_name="Rock")
    return s


def chair(c, high):
    s = trimesh.Scene()
    s.add_geometry(paint(detail(trimesh.creation.box([1, 0.1, 1]), high), c, "Wood"),
                   node_name="Seat", geom_name="Seat", transform=T(0, 1, 0))
    s.add_geometry(paint(detail(trimesh.creation.box([0.1, 1, 1]), high), c, "Wood"),
                   node_name="Backrest", geom_name="Backrest", transform=T(-0.45, 1.5, 0))
    leg = paint(trimesh.creation.box([0.1, 1, 0.1]), c, "Wood")
    for i, (x, z) in enumerate([(0.4, 0.4), (0.4, -0.4), (-0.4, 0.4), (-0.4, -0.4)]):
        s.add_geometry(leg.copy(), node_name=f"Chair_Leg_{i}", geom_name=f"Leg{i}", transform=T(x, 0.5, z))
    return s


def table(c, high):
    s = trimesh.Scene()
    s.add_geometry(paint(detail(trimesh.creation.box([2.5, 0.12, 1.4]), high), c, "Wood"),
                   node_name="Tabletop", geom_name="Tabletop", transform=T(0, 1.2, 0))
    leg = paint(trimesh.creation.box([0.12, 1.2, 0.12]), c, "Wood")
    for i, (x, z) in enumerate([(1.1, 0.6), (1.1, -0.6), (-1.1, 0.6), (-1.1, -0.6)]):
        s.add_geometry(leg.copy(), node_name=f"Table_Leg_{i}", geom_name=f"TLeg{i}", transform=T(x, 0.6, z))
    return s


def character(c, high):
    s = trimesh.Scene()
    cnt = [48, 48] if high else [6, 6]
    s.add_geometry(paint(trimesh.creation.capsule(height=1.2, radius=0.4, count=cnt), c, "Shirt"),
                   node_name="Torso", geom_name="Torso", transform=T(0, 1.6, 0) @ R("x", 90))
    s.add_geometry(paint(trimesh.creation.icosphere(subdivisions=4 if high else 1, radius=0.35),
                         PALETTE["pink"], "Skin"), node_name="Head", geom_name="Head", transform=T(0, 2.75, 0))
    limb = trimesh.creation.capsule(height=1.0, radius=0.13, count=cnt)
    for n, (x, y) in {"Arm_L": (0.6, 1.7), "Arm_R": (-0.6, 1.7), "Leg_L": (0.2, 0.55), "Leg_R": (-0.2, 0.55)}.items():
        s.add_geometry(paint(limb.copy(), c, "Shirt"), node_name=n, geom_name=n, transform=T(x, y, 0) @ R("x", 90))
    return s


def house(c, high):
    s = trimesh.Scene()
    s.add_geometry(paint(detail(trimesh.creation.box([4, 3, 4]), high), c, "Wall"),
                   node_name="Walls", geom_name="Walls", transform=T(0, 1.5, 0))
    roof = trimesh.creation.cone(radius=3.2, height=2, sections=4 if not high else 64)
    s.add_geometry(paint(roof, PALETTE["brown"], "Roof_Tiles"), node_name="Roof", geom_name="Roof",
                   transform=T(0, 3, 0) @ R("x", -90) @ R("z", 45))
    s.add_geometry(paint(trimesh.creation.box([0.1, 1.6, 0.9]), PALETTE["brown"], "DoorWood"),
                   node_name="Door", geom_name="Door", transform=T(2.0, 0.8, 0))
    return s


def sword(c, high):
    s = trimesh.Scene()
    s.add_geometry(paint(detail(trimesh.creation.box([0.08, 2.5, 0.25]), high), PALETTE["grey"], "Steel"),
                   node_name="Blade", geom_name="Blade", transform=T(0, 1.6, 0))
    s.add_geometry(paint(trimesh.creation.box([0.15, 0.6, 0.15]), c, "Grip"),
                   node_name="Hilt", geom_name="Hilt", transform=T(0, 0, 0))
    s.add_geometry(paint(trimesh.creation.box([0.15, 0.12, 0.9]), c, "Grip"),
                   node_name="Guard", geom_name="Guard", transform=T(0, 0.35, 0))
    return s


def crate(c, high):
    s = trimesh.Scene()
    s.add_geometry(paint(detail(trimesh.creation.box([1, 1, 1]), high), c, "CrateWood"),
                   node_name="Crate", geom_name="Crate", transform=T(0, 0.5, 0))
    return s


BUILDERS = [car, car, truck, plane, tree, rock, chair, table, character, house, sword, crate]


def save_obj(scene, folder, stem):
    """Write OBJ + MTL by hand so part names and colours are kept."""
    lines, mtl, offset = [f"mtllib {stem}.mtl"], [], 1
    for node in scene.graph.nodes_geometry:
        tf, gname = scene.graph[node]
        m = scene.geometry[gname].copy()
        m.apply_transform(tf)
        mat = m.visual.material
        col = np.array(mat.baseColorFactor[:3]) / 255.0
        mname = f"{mat.name}_{node}"
        mtl += [f"newmtl {mname}", f"Kd {col[0]:.3f} {col[1]:.3f} {col[2]:.3f}", ""]
        lines.append(f"o {node}")
        lines.append(f"usemtl {mname}")
        lines += [f"v {x:.4f} {y:.4f} {z:.4f}" for x, y, z in m.vertices]
        lines += [f"f {a + offset} {b + offset} {c + offset}" for a, b, c in m.faces]
        offset += len(m.vertices)
    open(os.path.join(folder, stem + ".obj"), "w").write("\n".join(lines))
    open(os.path.join(folder, stem + ".mtl"), "w").write("\n".join(mtl))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=60)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "sample_assets"))
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    random.seed(args.seed)
    np.random.seed(args.seed)
    os.makedirs(args.out, exist_ok=True)

    nature_cols = ["green", "green", "orange", "yellow"]
    truth = {"car": "vehicle", "truck": "vehicle", "plane": "vehicle", "tree": "nature", "rock": "nature",
             "chair": "furniture", "table": "furniture", "character": "character", "house": "building",
             "sword": "weapon", "crate": "prop"}
    labels = ["file,true_category,true_color,high_poly"]
    for i in range(1, args.count + 1):
        build = random.choice(BUILDERS)
        high = random.random() < 0.3
        if build in (tree,):
            cname = random.choice(nature_cols)
        elif build in (rock,):
            cname = random.choice(["grey", "brown", "black"])
        else:
            cname = random.choice(list(PALETTE))
        scene = build(PALETTE[cname], high)
        stem = f"asset_{i:04d}"
        if random.random() < 0.15 and not high:
            save_obj(scene, args.out, stem)
        else:
            scene.export(os.path.join(args.out, stem + ".glb"))
        ext = ".obj" if os.path.exists(os.path.join(args.out, stem + ".obj")) else ".glb"
        labels.append(f"{stem}{ext},{truth[build.__name__]},{cname},{int(high)}")
    # Answer key (NOT uploaded) - used by scripts/evaluate.py to measure accuracy
    open(os.path.join(args.out, "..", "sample_labels.csv"), "w").write("\n".join(labels))
    print(f"Created {args.count} assets in {os.path.abspath(args.out)}")


if __name__ == "__main__":
    main()

"""
analyzer.py - Metadata extraction for uploaded 3D files (GLB, GLTF, OBJ).

What it does, in plain words:
  1. Opens the 3D file with the `trimesh` library.
  2. Counts vertices and triangles (this tells us low-poly vs high-poly).
  3. Measures the model's size (bounding box).
  4. Reads every material's colour (or texture's average colour) and works out
     which colours cover the most surface area -> "dominant colours".
  5. Collects all the names inside the file (mesh names, node names, material
     names). Artists usually name parts like "Wheel_FL" or "Leaves", and those
     names are a strong hint for what the object is.
"""
import os
import re
import numpy as np
import trimesh

# Basic colour palette used to turn an RGB value into a colour word.
COLOR_NAMES = {
    "red": (200, 30, 30),
    "orange": (240, 130, 20),
    "yellow": (235, 210, 40),
    "green": (40, 160, 60),
    "blue": (30, 80, 210),
    "purple": (130, 50, 170),
    "pink": (240, 120, 180),
    "brown": (120, 75, 35),
    "black": (25, 25, 25),
    "white": (240, 240, 240),
    "grey": (128, 128, 128),
}

LOW_POLY_MAX = 5000      # triangles
MID_POLY_MAX = 20000


def rgb_to_name(rgb):
    """Map an (r, g, b) 0-255 colour to the nearest colour word."""
    r, g, b = [float(x) for x in rgb[:3]]
    mx, mn = max(r, g, b), min(r, g, b)
    # Greys: very low saturation
    if mx - mn < 25:
        if mx < 60:
            return "black"
        if mx > 210:
            return "white"
        return "grey"
    best, best_d = None, 1e9
    for name, (cr, cg, cb) in COLOR_NAMES.items():
        if name in ("black", "white", "grey"):
            continue
        d = (r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2
        if d < best_d:
            best, best_d = name, d
    return best


def _material_rgb(geom):
    """Return the main (r,g,b) colour of one mesh, or None."""
    visual = getattr(geom, "visual", None)
    if visual is None:
        return None, None
    try:
        if visual.kind == "vertex" or visual.kind == "face":
            cols = visual.vertex_colors if visual.kind == "vertex" else visual.face_colors
            return tuple(np.asarray(cols)[:, :3].mean(axis=0)), None
    except Exception:
        pass
    mat = getattr(visual, "material", None)
    if mat is None:
        return None, None
    name = getattr(mat, "name", None)
    # Texture -> average colour of the image
    for attr in ("baseColorTexture", "image"):
        img = getattr(mat, attr, None)
        if img is not None:
            try:
                arr = np.asarray(img.convert("RGB").resize((32, 32)))
                tint = np.array(getattr(mat, "baseColorFactor", None) or [255, 255, 255, 255])[:3]
                tint = tint / 255.0 if tint.max() > 1 else tint
                return tuple(arr.reshape(-1, 3).mean(axis=0) * tint), name
            except Exception:
                pass
    # Plain colour
    for attr in ("baseColorFactor", "main_color", "diffuse"):
        c = getattr(mat, attr, None)
        if c is not None:
            c = np.asarray(c, dtype=float)[:3]
            if c.max() <= 1.0:
                c = c * 255
            return tuple(c), name
    return None, name


def extract_metadata(path):
    """Open a 3D file and return a dict of metadata."""
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    meta = {
        "format": ext.upper(),
        "file_size": os.path.getsize(path),
        "vertices": 0,
        "triangles": 0,
        "mesh_count": 0,
        "materials": [],
        "part_names": [],
        "colors": [],
        "color_shares": {},
        "dimensions": [0, 0, 0],
        "textured": False,
        "poly_class": "unknown",
        "error": None,
    }
    try:
        scene = trimesh.load(path, force="scene")
    except Exception as e:  # broken / unsupported file
        meta["error"] = f"Could not read file: {e}"
        return meta

    color_area = {}
    names = set()
    materials = set()

    # Node names from the scene graph (e.g. "Wheel_FL")
    try:
        for node in scene.graph.nodes:
            if isinstance(node, str):
                names.add(node)
    except Exception:
        pass

    for gname, geom in scene.geometry.items():
        names.add(str(gname))
        if not hasattr(geom, "faces"):
            continue
        meta["mesh_count"] += 1
        # Count per instance in the scene (a wheel used 4 times counts 4 times)
        try:
            instances = max(1, len(scene.graph.geometry_nodes.get(gname, [])))
        except Exception:
            instances = 1
        meta["vertices"] += len(geom.vertices) * instances
        meta["triangles"] += len(geom.faces) * instances
        rgb, mname = _material_rgb(geom)
        if mname:
            materials.add(str(mname))
        mat = getattr(getattr(geom, "visual", None), "material", None)
        if mat is not None and (getattr(mat, "baseColorTexture", None) is not None
                                or getattr(mat, "image", None) is not None):
            meta["textured"] = True
        if rgb is not None:
            cname = rgb_to_name(rgb)
            try:
                area = float(geom.area) * instances
            except Exception:
                area = 1.0
            color_area[cname] = color_area.get(cname, 0) + area

    # Dominant colours = colours covering at least 15% of the surface
    total = sum(color_area.values()) or 1
    shares = {k: round(v / total, 3) for k, v in sorted(color_area.items(), key=lambda x: -x[1])}
    meta["color_shares"] = shares
    meta["colors"] = [k for k, v in shares.items() if v >= 0.15] or list(shares)[:1]

    try:
        ext3 = scene.extents
        meta["dimensions"] = [round(float(x), 3) for x in ext3]
    except Exception:
        pass

    # OBJ: remember the .mtl file so the browser can load colours too
    if ext == "obj":
        try:
            with open(path, "r", errors="ignore") as f:
                for line in f:
                    if line.startswith("mtllib"):
                        meta["mtllib"] = line.split(None, 1)[1].strip()
                        break
                    m = re.match(r"^[og]\s+(.+)", line)
                    if m:
                        names.add(m.group(1).strip())
        except Exception:
            pass

    t = meta["triangles"]
    meta["poly_class"] = "low-poly" if t <= LOW_POLY_MAX else ("mid-poly" if t <= MID_POLY_MAX else "high-poly")
    meta["part_names"] = sorted(n for n in names if n and n != "world" and not n.startswith("geometry_"))[:60]
    meta["materials"] = sorted(materials)[:30]
    return meta

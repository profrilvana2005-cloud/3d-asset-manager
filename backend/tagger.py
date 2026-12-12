"""
tagger.py - AI-based asset tagging and categorisation.

Two layers:

  1. Rule-based classifier (always on, no internet or API key needed).
     It looks at the names found inside the file (part / node / material names
     and the file name), plus the shape of the model, and scores each category.
     Example: parts named "Wheel_FL", "Body", "Windshield" -> vehicle.

  2. Vision AI (optional). If the environment variable ANTHROPIC_API_KEY is
     set, the browser sends a rendered picture of the model and Claude
     looks at it and returns a category, tags and a description. This is
     what handles files whose names give no hints.
"""
import os
import re
import json
import base64
import urllib.request

CATEGORIES = {
    "vehicle": ["car", "truck", "bus", "van", "wheel", "tire", "tyre", "vehicle", "bike",
                "motorcycle", "plane", "aircraft", "wing", "propeller", "boat", "ship", "hull",
                "windshield", "bumper", "chassis", "headlight", "tank", "train", "jeep", "taxi"],
    "character": ["character", "human", "person", "man", "woman", "head", "arm", "hand", "leg_l",
                  "leg_r", "torso", "spine", "hips", "eye", "hair", "body_mesh", "robot", "zombie",
                  "soldier", "npc", "avatar"],
    "furniture": ["chair", "table", "sofa", "couch", "desk", "shelf", "bed", "cabinet", "stool",
                  "seat", "backrest", "drawer", "tabletop", "bench", "lamp"],
    "nature": ["tree", "trunk", "leaf", "leaves", "bush", "rock", "stone", "flower", "grass",
               "plant", "branch", "pine", "foliage", "mushroom", "cactus"],
    "building": ["house", "building", "wall", "roof", "door", "window", "tower", "chimney",
                 "floor", "castle", "hut", "shop", "garage", "facade"],
    "weapon": ["sword", "blade", "gun", "rifle", "pistol", "barrel_gun", "axe", "bow", "spear",
               "shield", "hilt", "dagger", "weapon"],
    "prop": ["crate", "box", "barrel", "bottle", "cup", "can", "chest", "sign", "fence",
             "lantern", "bucket", "vase", "book", "prop"],
}


def _tokens(text):
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)          # CamelCase -> Camel Case
    return [t for t in re.split(r"[^a-zA-Z]+", text.lower()) if t]


def classify(filename, meta):
    """Rule-based category guess. Returns (category, confidence, evidence)."""
    words = _tokens(os.path.splitext(filename)[0])
    for n in meta.get("part_names", []) + meta.get("materials", []):
        words += _tokens(n)
    joined = " ".join(words)

    scores, evidence = {}, {}
    for cat, keys in CATEGORIES.items():
        hits = []
        for k in keys:
            k2 = k.replace("_", " ")
            if re.search(r"\b" + re.escape(k2) + r"s?\b", joined):
                hits.append(k2)
        if hits:
            scores[cat] = len(hits)
            evidence[cat] = hits

    # Shape hint: long and low objects look like vehicles, tall thin ones like trees/characters
    dims = list(meta.get("dimensions") or []) + [0, 0, 0]
    dx, dy, dz = dims[:3]
    if not scores and max(dx, dy, dz) > 0:
        horiz, height = max(dx, dz), dy
        if horiz > 1.6 * height:
            scores["vehicle"] = 0.5
            evidence["vehicle"] = ["wide, low shape"]
        elif height > 2.0 * horiz:
            scores["character"] = 0.5
            evidence["character"] = ["tall, narrow shape"]

    if not scores:
        return "uncategorized", 0.0, []
    best = max(scores, key=scores.get)
    total = sum(scores.values())
    conf = round(min(0.95, 0.4 + 0.15 * scores[best]) * (scores[best] / total), 2)
    return best, conf, evidence[best]


def build_tags(category, meta):
    tags = []
    if category and category != "uncategorized":
        tags.append(category)
    if meta.get("poly_class") and meta["poly_class"] != "unknown":
        tags.append(meta["poly_class"])
    tags += meta.get("colors", [])
    tags.append(meta.get("format", "").lower())
    tags.append("textured" if meta.get("textured") else "untextured")
    if meta.get("mesh_count", 0) > 1:
        tags.append("multi-part")
    return list(dict.fromkeys(t for t in tags if t))


def describe(category, meta, extra_tags=()):
    colors = " and ".join(meta.get("colors", [])) or "uncoloured"
    return (f"A {meta.get('poly_class', '')} {colors} {category} model "
            f"with {meta.get('triangles', 0):,} triangles in {meta.get('mesh_count', 0)} parts"
            + (f". Tags: {', '.join(extra_tags)}" if extra_tags else "") + ".")


def auto_tag(filename, meta):
    """Main entry: returns dict with category, confidence, tags, description."""
    category, conf, evidence = classify(filename, meta)
    tags = build_tags(category, meta)
    return {
        "category": category,
        "confidence": conf,
        "evidence": evidence,
        "tags": tags,
        "description": describe(category, meta),
        "tag_source": "rules",
    }


# ---------------------------------------------------------------- vision AI --
VISION_MODEL = os.environ.get("VISION_MODEL", "claude-haiku-5-5")


def vision_available():
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def vision_tag(png_bytes, meta):
    """Ask Claude to look at the rendered thumbnail. Returns dict or None."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    prompt = (
        "This is a rendered preview of a 3D asset. Metadata: "
        f"{meta.get('triangles')} triangles ({meta.get('poly_class')}), colours {meta.get('colors')}, "
        f"part names {meta.get('part_names', [])[:15]}.\n"
        f"Choose ONE category from: {', '.join(CATEGORIES)} or 'uncategorized'. "
        "Reply with JSON only: {\"category\": str, \"tags\": [5-8 short lowercase tags], "
        "\"description\": one sentence}."
    )
    body = {
        "model": VISION_MODEL,
        "max_tokens": 300,
        "messages": [{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                         "data": base64.b64encode(png_bytes).decode()}},
            {"type": "text", "text": prompt},
        ]}],
    }
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(body).encode(),
        headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                 "content-type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            out = json.loads(r.read())
        text = "".join(b.get("text", "") for b in out.get("content", []))
        data = json.loads(text[text.find("{"): text.rfind("}") + 1])
        cat = data.get("category", "uncategorized").lower()
        if cat not in CATEGORIES:
            cat = "uncategorized"
        tags = build_tags(cat, meta) + [t.lower() for t in data.get("tags", [])]
        return {
            "category": cat,
            "confidence": 0.9,
            "evidence": ["vision model"],
            "tags": list(dict.fromkeys(tags)),
            "description": data.get("description") or describe(cat, meta),
            "tag_source": "vision",
        }
    except Exception as e:
        print("Vision tagging failed:", e)
        return None

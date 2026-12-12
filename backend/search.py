"""
search.py - Natural-language (semantic) search over assets.

How a query like "Find all low-poly vehicle models with a red colour theme"
is handled:

  Step 1 - Understand the query.
           We pull out structured filters the user clearly asked for:
             poly level  -> "low-poly"
             category    -> "vehicle"   (also understands car, truck, plane...)
             colour      -> "red"       (also understands crimson, scarlet...)
  Step 2 - Filter assets that match those filters.
  Step 3 - Rank what is left by text similarity between the query and each
           asset's description + tags (TF-IDF cosine similarity, or sentence
           embeddings if the optional `sentence-transformers` package is
           installed).
  Step 4 - If nothing matches every filter, relax the filters and return the
           closest matches instead, and say so.
"""
import re
import numpy as np

CATEGORY_SYNONYMS = {
    "vehicle": ["vehicle", "car", "truck", "bus", "van", "automobile", "bike", "motorcycle",
                "plane", "aircraft", "boat", "ship", "transport", "jeep", "taxi", "train"],
    "character": ["character", "human", "person", "people", "man", "woman", "robot", "npc",
                  "avatar", "figure", "humanoid"],
    "furniture": ["furniture", "chair", "table", "sofa", "couch", "desk", "shelf", "bed", "stool",
                  "bench", "seat"],
    "nature": ["nature", "tree", "plant", "rock", "stone", "bush", "flower", "foliage",
               "vegetation", "forest"],
    "building": ["building", "house", "home", "tower", "architecture", "hut", "castle", "structure"],
    "weapon": ["weapon", "sword", "gun", "rifle", "axe", "bow", "spear", "shield", "dagger"],
    "prop": ["prop", "crate", "box", "barrel", "bottle", "chest", "lantern", "bucket"],
}

COLOR_SYNONYMS = {
    "red": ["red", "crimson", "scarlet", "maroon", "ruby"],
    "orange": ["orange", "amber"],
    "yellow": ["yellow", "gold", "golden"],
    "green": ["green", "emerald", "lime", "olive"],
    "blue": ["blue", "navy", "azure", "cyan", "teal"],
    "purple": ["purple", "violet", "magenta"],
    "pink": ["pink", "rose"],
    "brown": ["brown", "wooden", "wood", "tan"],
    "black": ["black", "dark"],
    "white": ["white"],
    "grey": ["grey", "gray", "silver", "metallic"],
}

POLY_PATTERNS = {
    "low-poly": r"\blow[\s\-]?poly\b|\blowpoly\b|\bsimple\b|\bminimal\b|\bstylized\b|\bmobile[\s\-]friendly\b",
    "high-poly": r"\bhigh[\s\-]?poly\b|\bhighpoly\b|\bdetailed\b|\brealistic\b|\bhigh[\s\-]?detail\b",
    "mid-poly": r"\bmid[\s\-]?poly\b|\bmedium[\s\-]?poly\b",
}

STOP = set("find all show me the a an with of in models model assets asset that are is "
           "colour color theme themed please get list any some for and or".split())


def _word_in(words, text):
    return any(re.search(r"\b" + re.escape(w) + r"s?\b", text) for w in words)


def parse_query(q):
    ql = q.lower()
    filters = {}
    for level, pat in POLY_PATTERNS.items():
        if re.search(pat, ql):
            filters["poly_class"] = level
            break
    cats = [c for c, syn in CATEGORY_SYNONYMS.items() if _word_in(syn, ql)]
    if cats:
        filters["category"] = cats
    cols = [c for c, syn in COLOR_SYNONYMS.items() if _word_in(syn, ql)]
    if cols:
        filters["colors"] = cols
    return filters


def _matches(asset, filters):
    if "poly_class" in filters and asset["meta"].get("poly_class") != filters["poly_class"]:
        return False
    if "category" in filters and asset["category"] not in filters["category"]:
        return False
    if "colors" in filters:
        a_cols = set(asset["meta"].get("colors", [])) | set(asset["tags"])
        if not set(filters["colors"]) & a_cols:
            return False
    return True


# ---- text similarity ---------------------------------------------------------
_embedder = None


def _get_embedder():
    """Use sentence-transformers if installed (true semantic embeddings)."""
    global _embedder
    if _embedder is None:
        try:
            from sentence_transformers import SentenceTransformer
            _embedder = SentenceTransformer("all-MiniLM-L6-v2")
        except Exception:
            _embedder = False
    return _embedder


def _expand(text):
    """Add synonyms so 'car' also matches 'vehicle' text, etc."""
    t = text.lower()
    extra = []
    for c, syn in {**CATEGORY_SYNONYMS, **COLOR_SYNONYMS}.items():
        if _word_in(syn, t):
            extra.append(c)
    return t + " " + " ".join(extra)


def similarity(query, docs):
    if not docs:
        return np.array([])
    emb = _get_embedder()
    if emb:
        vecs = emb.encode([query] + docs, normalize_embeddings=True)
        return vecs[1:] @ vecs[0]
    from sklearn.feature_extraction.text import TfidfVectorizer
    vec = TfidfVectorizer(stop_words=list(STOP))
    try:
        m = vec.fit_transform([_expand(query)] + [_expand(d) for d in docs])
    except ValueError:  # query had only stop-words
        return np.zeros(len(docs))
    return (m[1:] @ m[0].T).toarray().ravel()


def asset_text(a):
    return " ".join([a["filename"], a["category"], a["description"], " ".join(a["tags"]),
                     " ".join(a["meta"].get("part_names", [])[:20])])


def search(query, assets, limit=200):
    filters = parse_query(query)
    exact = [a for a in assets if _matches(a, filters)] if filters else list(assets)
    relaxed = False
    pool = exact
    if not pool:
        # Relax: drop colour, then poly, keep category
        for drop in (["colors"], ["colors", "poly_class"], ["colors", "poly_class", "category"]):
            f2 = {k: v for k, v in filters.items() if k not in drop}
            pool = [a for a in assets if _matches(a, f2)]
            if pool:
                relaxed = True
                break
    scores = similarity(query, [asset_text(a) for a in pool])
    ranked = sorted(zip(pool, scores), key=lambda x: -x[1])
    if not filters:
        ranked = [(a, s) for a, s in ranked if s > 0.01]
    return {
        "query": query,
        "understood": filters,
        "relaxed": relaxed,
        "engine": "embeddings" if _get_embedder() else "tf-idf + synonyms",
        "results": [dict(a, score=round(float(s), 3)) for a, s in ranked[:limit]],
        "total": len(ranked),
    }

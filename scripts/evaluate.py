"""
evaluate.py - Measures how accurate the automatic tagging is on the generated samples.
Usage (after generate_samples.py):  python scripts/evaluate.py
"""
import os, sys, csv, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "backend"))
from analyzer import extract_metadata
from tagger import auto_tag

folder = os.path.join(HERE, "..", "sample_assets")
rows = list(csv.DictReader(open(os.path.join(HERE, "..", "sample_labels.csv"))))
ok_cat = ok_col = 0
confusion = collections.Counter()
for r in rows:
    meta = extract_metadata(os.path.join(folder, r["file"]))
    tag = auto_tag(r["file"], meta)
    ok_cat += tag["category"] == r["true_category"]
    ok_col += r["true_color"] in meta["colors"]
    if tag["category"] != r["true_category"]:
        confusion[(r["true_category"], tag["category"])] += 1
n = len(rows)
print(f"Assets: {n}")
print(f"Category accuracy: {ok_cat}/{n} = {ok_cat / n:.1%}")
print(f"Main colour found: {ok_col}/{n} = {ok_col / n:.1%}")
for (t, p), c in confusion.most_common():
    print(f"  {c} x  {t} -> tagged as {p}")

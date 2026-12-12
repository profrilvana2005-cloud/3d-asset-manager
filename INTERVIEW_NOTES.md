# Notes to study before submitting

Read the code in this order: `backend/analyzer.py` → `tagger.py` → `search.py` → `app.py` → `frontend/app.js`.
Each file opens with a plain-English explanation. Make sure you can explain every file in your own words,
and try changing something small (a threshold, a keyword, a colour) to see what happens.

## Questions the interviewer is likely to ask

**1. How do you decide what counts as "low-poly"?**
By triangle count from the file: ≤ 5,000 is low, ≤ 20,000 is mid, anything above is high. The thresholds are
constants at the top of `analyzer.py`. In a real product they would depend on the target platform (mobile or PC).

**2. How do you get the "colour theme" of a model?**
Each mesh has a material with a base colour, or a texture whose average colour we take. We convert RGB to the
nearest colour name and weight each colour by that mesh's surface area. Any colour covering 15% or more of the
surface counts as dominant. A red car with black tyres is therefore "red + black", with red first.

**3. Is the tagging really "AI"?**
There are two layers. The first is a rule-based classifier that reads the part names inside the file (artists
name parts "Wheel_FL", "Leaves" and so on), which is fast and free. The second, optional layer is a vision model
that looks at the rendered preview, for files with useless names. Be honest that the rule layer is heuristic.
Its strength is that every tag comes with evidence ("Why: wheel, windshield").

**4. How does the search understand a sentence?**
It runs in two steps. First, query understanding pulls out structured filters (category, poly level, colour)
using synonym lists (car → vehicle, crimson → red). Second, ranking orders the remaining assets by text
similarity (TF-IDF cosine) between the query and each asset's description and tags. If sentence-transformers is
installed, real embeddings are used instead. If nothing passes every filter, the filters are relaxed and the
banner says so.

**5. Why render thumbnails in the browser rather than on the server?**
Rendering 3D on a server needs a GPU or a headless browser. The browser already has WebGL and Three.js, so it
renders each model once, uploads a PNG, and the server stores it. That same image is what the vision AI looks at.

**6. How would you scale this to 1 million assets?**
- Store files in S3 or another object store, not on local disk
- Move from SQLite to PostgreSQL with pgvector for embedding search
- Run analysis in a background job queue (Celery or Redis) so uploads return straight away
- Render thumbnails on the server with headless GPU workers
- Use pagination and a CDN for thumbnails

**7. What's missing, and how would you add it?**
- **Login/roles:** a users table, JWT tokens, and a role check on each route
- **Version control:** an `asset_versions` table; uploading a new file for the same asset adds a row and bumps `version`
- **Comments:** a `comments` table linked to the asset and user, shown in the viewer panel
- **Admin dashboard:** charts built from `/api/stats`

**8. How did you test it?**
`scripts/generate_samples.py` makes 500 untagged models with an answer key, and `scripts/evaluate.py` measures
how accurate the tagging is.

## 2-minute demo script (for the video)
1. Show the empty app, then upload the `sample_assets` folder (500 files) and point out the tags arriving.
2. Show the category chips and stats: everything was sorted automatically.
3. Search "Find all low-poly vehicle models with a red colour theme" and point at the "Understood:" banner.
4. Open a result: rotate it, zoom, and walk through the metadata, the tags and the "Why".
5. Try another search ("wooden furniture", "high-poly characters").
6. Open http://localhost:8000/docs to show the API documentation.
7. Close with the limits and next steps from the README.

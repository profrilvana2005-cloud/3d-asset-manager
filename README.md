# 3D Asset Manager — AI-powered prototype

A local web app for uploading, auto-tagging, searching and previewing 3D assets (GLB, GLTF, OBJ).
It focuses on the brief's **Advanced Challenge**: upload hundreds of files that nobody has tagged, then
find them with plain-English searches like *"Find all low-poly vehicle models with a red colour theme"*.

## Features in this prototype

| Requirement from the brief | Status |
|---|---|
| Upload GLB / GLTF / OBJ (bulk upload, whole folders) | ✅ |
| 3D preview with Three.js (rotate, zoom, pan) | ✅ |
| Metadata extraction: triangles, vertices, meshes, size, colours, textures, part names | ✅ |
| AI tagging and categorisation (rules + optional vision AI) | ✅ |
| Semantic / natural-language search | ✅ |
| Activity history per asset | ✅ (basic) |
| Library stats: storage, categories, poly levels | ✅ (basic) |
| API documentation | ✅ auto-generated at `/docs` |
| Login, roles, projects UI, version control, comments | 🔜 planned (database already has `projects` and `version` fields) |

## Run it (about 5 minutes)

Needs **Python 3.10+** and an internet connection (the page loads Three.js from a CDN).

```bash
pip install -r requirements.txt
python scripts/generate_samples.py --count 500   # makes 500 test files in sample_assets/
```

Start the server:
- **Windows:** double-click `run.bat`
- **Mac/Linux:** `./run.sh`
- or by hand: `cd backend` then `python -m uvicorn app:app --port 8000`

Open **http://localhost:8000**, click **Upload a whole folder**, pick `sample_assets`, then try the example searches.
Interactive API docs: **http://localhost:8000/docs**

### Optional: vision AI tagging
For real-world files whose part names tell you nothing, set an API key before starting the server. Each model's
preview image is then sent to a vision model, which returns the category, tags and a description:

```bash
set ANTHROPIC_API_KEY=your-key        # Windows (cmd)
export ANTHROPIC_API_KEY=your-key     # Mac/Linux
```

### Optional: embedding search
`pip install sentence-transformers` switches ranking from TF-IDF to sentence embeddings (all-MiniLM-L6-v2). No code change needed.

### Check tagging accuracy
```bash
python scripts/evaluate.py
```
The generator also writes an answer key (`sample_labels.csv`, never uploaded), and this script compares the
automatic tags against it.

## Architecture

```
Browser (frontend/)                      Python server (backend/)
──────────────────                       ────────────────────────
Upload files ───────── POST /api/upload ──► analyzer.py  read file with trimesh → metadata
                                           tagger.py    category + tags (+ vision AI)
                                           SQLite       save asset row
Three.js renders a preview ─ POST /thumbnail ─► save PNG (vision AI re-tags if enabled)
Search box ─────────── GET /api/search ───► search.py    understand query → filter → rank
Click a card ───────── GET /api/assets/id ─► metadata + activity; Three.js viewer loads the file
```

**Tech stack:** FastAPI (Python), SQLite, trimesh, scikit-learn, Three.js (GLTFLoader, OBJLoader, MTLLoader, OrbitControls).

## How the AI parts work

1. **Metadata extraction** (`analyzer.py`): counts triangles to get the poly level (low ≤ 5k, mid ≤ 20k,
   high > 20k), reads each material's colour, and weights it by surface area to find the dominant colours.
   It also collects the part, node and material names in the file.
2. **Tagging** (`tagger.py`): matches part names against keyword lists for each category (for example "Wheel",
   "Windshield" → vehicle) and falls back to shape hints. Each result includes a confidence score and the
   "why" evidence. When an API key is set, a vision model looks at the rendered preview instead.
3. **Search** (`search.py`): pulls structured filters out of the query (category, poly level, colour), with
   synonyms such as car → vehicle and crimson → red. It applies those filters, then ranks the rest by text
   similarity. If nothing matches every filter, it relaxes them and says so on screen.

## API summary

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/upload` | Upload one or many files (`files`, multipart). Returns new asset ids |
| GET | `/api/assets?category=` | List assets |
| GET | `/api/assets/{id}` | One asset with metadata and activity |
| PATCH | `/api/assets/{id}` | Fix category or tags by hand (`{"category": "...", "tags": [...]}`) |
| DELETE | `/api/assets/{id}` | Delete an asset |
| POST | `/api/assets/{id}/thumbnail` | Save the preview image; re-tag with vision AI if enabled |
| GET | `/api/search?q=` | Natural-language search. Returns `understood` filters plus ranked results |
| GET | `/api/stats` | Totals by category, poly level and format, plus storage |
| DELETE | `/api/assets` | Reset the library |

## Database schema
See `backend/schema.sql`. Tables: `projects`, `assets` (file info, category, tags, description, metadata JSON,
version) and `activity` (upload/tag/edit history).

## Known limits and next steps
- The sample files have meaningful part names, which is why the rule tagger scores 100% on them. Real files are
  often messier, and that's what the vision AI layer is for.
- Next steps: JWT login with roles (admin / designer / viewer), project pages, uploading a new version of an
  asset (keeping old versions), comments, and moving storage to S3 with a PostgreSQL + pgvector database.

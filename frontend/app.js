// app.js - Front end: upload, grid, search, 3D viewer and thumbnail rendering.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { OBJLoader } from "three/addons/loaders/OBJLoader.js";
import { MTLLoader } from "three/addons/loaders/MTLLoader.js";

const $ = (id) => document.getElementById(id);
const SWATCH = { red: "#c81e1e", orange: "#f08214", yellow: "#ebd228", green: "#28a03c", blue: "#1e50d2",
  purple: "#8232aa", pink: "#f078b4", brown: "#784b23", black: "#191919", white: "#f0f0f0", grey: "#808080" };

let allAssets = [];
let activeCat = null;
let searchMode = false;

// ------------------------------------------------------------------ API ---
async function api(path, opts) {
  const r = await fetch(path, opts);
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

async function refresh() {
  const data = await api("/api/assets");
  allAssets = data.assets;
  if (!searchMode) renderGrid(filtered(allAssets));
  renderStats();
  queueThumbnails();
}

const filtered = (list) => (activeCat ? list.filter((a) => a.category === activeCat) : list);

// ------------------------------------------------------------- rendering ---
function renderGrid(list, withScore = false) {
  const grid = $("grid");
  grid.innerHTML = "";
  $("empty").classList.toggle("hidden", list.length > 0 || searchMode);
  for (const a of list) {
    const el = document.createElement("div");
    el.className = "asset";
    el.dataset.id = a.id;
    const m = a.meta;
    el.innerHTML = `
      <div class="thumb">${a.thumbnail_url ? `<img src="${a.thumbnail_url}?v=${a.id}" loading="lazy">` : "rendering…"}</div>
      <div class="meta">
        <div class="name" title="${a.filename}">${a.filename}</div>
        <span class="cat">${a.category}</span>
        ${withScore ? `<span class="score">match ${(a.score * 100).toFixed(0)}%</span>` : ""}
        <div class="tags">${(m.colors || []).map((c) => `<span class="swatch" style="background:${SWATCH[c] || "#555"}"></span>`).join("")}
          ${m.poly_class} · ${Number(m.triangles).toLocaleString()} tris</div>
      </div>`;
    el.onclick = () => openViewer(a.id);
    grid.appendChild(el);
  }
  // Render previews for the cards on screen first
  const visible = list.filter((a) => !a.thumbnail_url).map((a) => a.id);
  for (let i = visible.length - 1; i >= 0; i--) {
    const k = thumbQueue.indexOf(visible[i]);
    if (k > -1) thumbQueue.splice(k, 1);
    thumbQueue.unshift(visible[i]);
  }
}

async function renderStats() {
  const s = await api("/api/stats");
  const mb = (s.total_storage_bytes / 1048576).toFixed(1);
  $("stats").innerHTML = `<b>${s.total_assets}</b> assets · ${mb} MB<br>
    Low-poly ${s.by_poly_class["low-poly"] || 0} · Mid ${s.by_poly_class["mid-poly"] || 0} · High ${s.by_poly_class["high-poly"] || 0}<br>
    AI tagging: ${s.vision_ai ? "rules + vision AI" : "rules (add API key for vision AI)"}`;
  const chips = $("catFilters");
  chips.innerHTML = "";
  for (const [cat, n] of Object.entries(s.by_category)) {
    const c = document.createElement("span");
    c.className = "chip" + (cat === activeCat ? " active" : "");
    c.textContent = `${cat} (${n})`;
    c.onclick = () => {
      activeCat = activeCat === cat ? null : cat;
      clearSearch();
      renderStats();
    };
    chips.appendChild(c);
  }
}

// ---------------------------------------------------------------- upload ---
async function uploadFiles(fileList) {
  const files = [...fileList];
  const models = files.filter((f) => /\.(glb|gltf|obj)$/i.test(f.name));
  const helpers = files.filter((f) => !/\.(glb|gltf|obj)$/i.test(f.name));
  if (!models.length) return alert("No GLB, GLTF or OBJ files found.");
  // Send in chunks of 40 models; each chunk carries its matching .mtl and other helper files.
  const CHUNK = 40;
  let done = 0, errors = [];
  for (let i = 0; i < models.length; i += CHUNK) {
    const part = models.slice(i, i + CHUNK);
    const fd = new FormData();
    const stems = new Set(part.map((f) => f.name.replace(/\.[^.]+$/, "")));
    part.forEach((f) => fd.append("files", f));
    helpers.forEach((f) => {
      const stem = f.name.replace(/\.[^.]+$/, "");
      if (!f.name.toLowerCase().endsWith(".mtl") || stems.has(stem)) fd.append("files", f);
    });
    $("progress").textContent = `Uploading & analysing ${Math.min(i + CHUNK, models.length)} / ${models.length}…`;
    const res = await api("/api/upload", { method: "POST", body: fd });
    done += res.uploaded;
    errors = errors.concat(res.errors);
  }
  $("progress").textContent = `✓ ${done} assets uploaded and auto-tagged` + (errors.length ? ` · ${errors.length} failed` : "");
  if (errors.length) console.warn(errors);
  await refresh();
}

const drop = $("drop");
$("fileInput").onchange = (e) => uploadFiles(e.target.files);
$("folderInput").onchange = (e) => uploadFiles(e.target.files);
drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
drop.ondragleave = () => drop.classList.remove("over");
drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("over"); uploadFiles(e.dataTransfer.files); };
$("resetBtn").onclick = async () => {
  if (!confirm("Delete all assets from the library?")) return;
  await api("/api/assets", { method: "DELETE" });
  activeCat = null;
  clearSearch();
  refresh();
};

// ---------------------------------------------------------------- search ---
async function runSearch(q) {
  if (!q.trim()) return clearSearch();
  searchMode = true;
  activeCat = null;
  const r = await api("/api/search?q=" + encodeURIComponent(q));
  const u = r.understood;
  const parts = [];
  if (u.category) parts.push(`category <b>${u.category.join(" / ")}</b>`);
  if (u.poly_class) parts.push(`detail <b>${u.poly_class}</b>`);
  if (u.colors) parts.push(`colour <b>${u.colors.join(" / ")}</b>`);
  $("banner").innerHTML = `Found <b>${r.total}</b> assets for “${q}”.
    ${parts.length ? "Understood: " + parts.join(", ") + "." : "Ranked by text similarity."}
    ${r.relaxed ? "<br>No exact match, so showing the closest assets." : ""}
    <span class="muted"> · engine: ${r.engine}</span>`;
  $("banner").classList.remove("hidden");
  const known = new Map(allAssets.map((a) => [a.id, a.thumbnail_url]));
  r.results.forEach((a) => (a.thumbnail_url = a.thumbnail_url || known.get(a.id)));
  renderGrid(r.results, true);
}

function clearSearch() {
  searchMode = false;
  $("q").value = "";
  $("banner").classList.add("hidden");
  renderGrid(filtered(allAssets));
}

$("searchForm").onsubmit = (e) => { e.preventDefault(); runSearch($("q").value); };
$("clearBtn").onclick = clearSearch;
document.querySelectorAll(".examples a").forEach((a) =>
  (a.onclick = () => { $("q").value = a.textContent; runSearch(a.textContent); }));

// ------------------------------------------------------------ 3D loading ---
function loadModel(asset) {
  return new Promise((resolve, reject) => {
    if (asset.format === "OBJ") {
      const finish = (materials) => {
        const loader = new OBJLoader();
        if (materials) loader.setMaterials(materials);
        loader.load(asset.file_url, resolve, undefined, reject);
      };
      if (asset.mtl_url) {
        const ml = new MTLLoader();
        ml.setResourcePath(asset.file_url.substring(0, asset.file_url.lastIndexOf("/") + 1));
        ml.load(asset.mtl_url, (m) => { m.preload(); finish(m); }, undefined, () => finish(null));
      } else finish(null);
    } else {
      new GLTFLoader().load(asset.file_url, (g) => resolve(g.scene), undefined, reject);
    }
  });
}

function makeScene() {
  const scene = new THREE.Scene();
  scene.add(new THREE.HemisphereLight(0xffffff, 0x334455, 1.6));
  const sun = new THREE.DirectionalLight(0xffffff, 2.2);
  sun.position.set(5, 10, 7);
  scene.add(sun);
  return scene;
}

function frame(object, camera, controls) {
  const box = new THREE.Box3().setFromObject(object);
  const size = box.getSize(new THREE.Vector3()).length() || 1;
  const center = box.getCenter(new THREE.Vector3());
  object.position.sub(center);                      // centre the model at origin
  camera.near = size / 100; camera.far = size * 100;
  // Distance so the whole bounding sphere fits in the camera's field of view
  const dist = (size / 2) / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2)) * 1.05;
  camera.position.copy(new THREE.Vector3(1, 0.6, 1).normalize().multiplyScalar(dist));
  camera.lookAt(0, 0, 0);
  camera.updateProjectionMatrix();
  if (controls) { controls.target.set(0, 0, 0); controls.update(); }
}

// ------------------------------------------------- thumbnails (offscreen) ---
let thumbRenderer = null;
const thumbQueue = [];
let thumbBusy = false;

function queueThumbnails() {
  for (const a of allAssets) if (!a.thumbnail_url && !thumbQueue.includes(a.id)) thumbQueue.push(a.id);
  processThumbs();
}

async function processThumbs() {
  if (thumbBusy) return;
  thumbBusy = true;
  if (!thumbRenderer) {
    thumbRenderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
    thumbRenderer.setSize(256, 256);
  }
  let count = 0;
  while (thumbQueue.length) {
    const id = thumbQueue.shift();
    const a = allAssets.find((x) => x.id === id);
    if (!a) continue;
    try {
      const obj = await loadModel(a);
      const scene = makeScene();
      scene.add(obj);
      const cam = new THREE.PerspectiveCamera(40, 1, 0.1, 1000);
      frame(obj, cam);
      thumbRenderer.render(scene, cam);
      const blob = await new Promise((r) => thumbRenderer.domElement.toBlob(r, "image/png"));
      const fd = new FormData();
      fd.append("file", blob, `${id}.png`);
      await api(`/api/assets/${id}/thumbnail`, { method: "POST", body: fd });
      a.thumbnail_url = `/thumbs/${id}.png`;
      const img = document.querySelector(`.asset[data-id="${id}"] .thumb`);
      if (img) img.innerHTML = `<img src="${a.thumbnail_url}?t=${Date.now()}">`;
      scene.traverse((o) => { o.geometry?.dispose?.(); });
      count++;
    } catch (e) {
      console.warn("Thumbnail failed for", a.filename, e);
    }
    $("progress").textContent = thumbQueue.length ? `Rendering previews… ${thumbQueue.length} left` : $("progress").textContent;
  }
  thumbBusy = false;
  if (count) { const d = await api("/api/assets"); allAssets = d.assets; renderStats(); }
}

// ---------------------------------------------------------------- viewer ---
let viewer = null;

async function openViewer(id) {
  const a = await api(`/api/assets/${id}`);
  $("modal").classList.remove("hidden");
  $("mTitle").textContent = a.filename;
  const m = a.meta;
  const dims = (m.dimensions || []).map((d) => d.toFixed(2)).join(" × ");
  $("mBody").innerHTML = `
    <span class="cat">${a.category}</span>
    <span class="muted"> confidence ${(a.confidence * 100).toFixed(0)}% · by ${a.tag_source}</span>
    <p class="muted">${a.description}</p>
    <div class="section-title">AI tags</div>
    <div class="chips">${a.tags.map((t) => `<span class="chip">${t}</span>`).join("")}</div>
    ${a.evidence?.length ? `<p class="muted">Why: ${a.evidence.join(", ")}</p>` : ""}
    <div class="section-title">Extracted metadata</div>
    <table class="kv">
      <tr><td>Format</td><td>${a.format}</td></tr>
      <tr><td>File size</td><td>${(a.file_size / 1024).toFixed(1)} KB</td></tr>
      <tr><td>Triangles</td><td>${Number(m.triangles).toLocaleString()} (${m.poly_class})</td></tr>
      <tr><td>Vertices</td><td>${Number(m.vertices).toLocaleString()}</td></tr>
      <tr><td>Meshes</td><td>${m.mesh_count}</td></tr>
      <tr><td>Dimensions</td><td>${dims}</td></tr>
      <tr><td>Colours</td><td>${Object.entries(m.color_shares || {}).map(([c, s]) =>
        `<span class="swatch" style="background:${SWATCH[c] || "#555"}"></span>${c} ${(s * 100).toFixed(0)}%`).join("<br>")}</td></tr>
      <tr><td>Textured</td><td>${m.textured ? "yes" : "no"}</td></tr>
      <tr><td>Parts</td><td>${(m.part_names || []).slice(0, 12).join(", ")}</td></tr>
      <tr><td>Version</td><td>v${a.version}</td></tr>
    </table>
    <div class="section-title">Activity</div>
    <ul class="activity">${a.activity.map((x) =>
      `<li>${x.action} – ${new Date(x.created_at * 1000).toLocaleString()}</li>`).join("")}</ul>`;

  const box = $("viewer");
  box.innerHTML = `<div class="hint">Drag to rotate · scroll to zoom · right-drag to pan</div>`;
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(window.devicePixelRatio);
  renderer.setSize(box.clientWidth, box.clientHeight);
  box.prepend(renderer.domElement);
  const scene = makeScene();
  const grid = new THREE.GridHelper(10, 20, 0x445066, 0x2a3142);
  scene.add(grid);
  const cam = new THREE.PerspectiveCamera(45, box.clientWidth / box.clientHeight, 0.1, 1000);
  const controls = new OrbitControls(cam, renderer.domElement);
  controls.enableDamping = true;
  const obj = await loadModel(a);
  scene.add(obj);
  frame(obj, cam, controls);
  const s = new THREE.Box3().setFromObject(obj).getSize(new THREE.Vector3());
  grid.position.y = -s.y / 2;
  grid.scale.setScalar(Math.max(s.x, s.z, 1) / 4);
  let running = true;
  (function loop() {
    if (!running) return;
    controls.update();
    renderer.render(scene, cam);
    requestAnimationFrame(loop);
  })();
  viewer = { stop: () => { running = false; renderer.dispose(); } };
}

function closeViewer() {
  viewer?.stop();
  viewer = null;
  $("modal").classList.add("hidden");
}
$("closeBtn").onclick = closeViewer;
$("modal").onclick = (e) => { if (e.target.id === "modal") closeViewer(); };
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeViewer(); });

refresh();

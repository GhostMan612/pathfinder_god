// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================
// Minimal encounter-stage island. Three.js is pinned at 0.170.0 (jsDelivr).
import * as THREE from 'https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js';
import { MessageBus, applyScenePatch } from './message_bus.js';

const THREE_VERSION = '0.170.0';
const mount = document.getElementById('three-mount');
const canvas2d = document.getElementById('grid2d');
const statusEl = document.getElementById('status');
const logEl = document.getElementById('log');
const requestedCampaignId = new URLSearchParams(location.search).get('campaign_id');
const requestedNumber = Number(requestedCampaignId);
if (requestedCampaignId && Number.isSafeInteger(requestedNumber) &&
    requestedNumber >= 1 && requestedNumber <= 2147483647) {
  document.getElementById('campaign-id').value = String(requestedNumber);
}

let sceneData = null;
let sceneEncounterId = null;
let ws = null;
let renderer = null;
let threeScene = null;
let camera = null;

// MessageBus (REA pass-1 §5.4a; Owlbear SDK MessageBus protocol, ported —
// see message_bus.js). The stage page is a top-level page, not an embedded
// panel, so no host handshake arrives and the bus stays dormant
// (ready === false) until a plugin host embeds it. It is still the local
// event hub for scene updates: both the WebSocket frames below and (later)
// plugin postMessages dispatch through it, so handlers register once.
const bus = new MessageBus(window.location.origin);
bus.on('scene.full', (data) => {
  if (data && data.scene) setScene(data.scene, data.encounter_id ?? null);
});
bus.on('scene.patch', (data) => {
  if (!data || !Array.isArray(data.patches)) return;
  if (!sceneData || (data.encounter_id ?? null) !== sceneEncounterId) {
    // A patch is only meaningful against the scene it was diffed from.
    // Never apply one blindly: the client either holds no scene or a
    // different encounter's, so keep the last good scene and say so.
    setStatus('Scene update arrived before the scene — use Fetch current scene.');
    log('Ignored scene.patch: no matching scene held.');
    return;
  }
  try {
    const next = applyScenePatch(sceneData, data.patches);
    setScene(next, sceneEncounterId);
    log(`Applied ${data.patches.length} scene patch(es).`);
  } catch (err) {
    setStatus('Scene patch failed — use Fetch current scene.');
    log(`scene.patch rejected: ${err.message}`);
  }
});

function campaignId() {
  const n = Number(document.getElementById('campaign-id').value || 1);
  return Number.isFinite(n) && n > 0 ? Math.floor(n) : 1;
}

function apiKey() {
  return (document.getElementById('api-key').value || '').trim();
}

function setStatus(text) { statusEl.textContent = text; }
const MAX_LOG_CHARS = 16_384;
function log(text) {
  const next = String(text ?? '') + (logEl.textContent ? '\n' + logEl.textContent : '');
  logEl.textContent = next.slice(0, MAX_LOG_CHARS);
}

function tokenColor(token) {
  if (token.color) return token.color;
  if (token.kind === 'hero') return '#4fc3f7';
  if (token.kind === 'monster') return '#ef5350';
  if (token.kind === 'npc') return '#81c784';
  if (token.kind === 'loot') return '#ffd54f';
  return '#b0bec5';
}

// ── 2D grid ──────────────────────────────────────────────────────────
function draw2d(scene) {
  const ctx = canvas2d.getContext('2d');
  ctx.clearRect(0, 0, canvas2d.width, canvas2d.height);
  if (!scene || !scene.grid) return;
  const gw = Math.max(1, scene.grid.w | 0);
  const gh = Math.max(1, scene.grid.h | 0);
  const pad = 12;
  const cell = Math.max(4, Math.min(
    (canvas2d.width - pad * 2) / gw,
    (canvas2d.height - pad * 2) / gh
  ));
  const ox = (canvas2d.width - cell * gw) / 2;
  const oy = (canvas2d.height - cell * gh) / 2;

  ctx.fillStyle = '#080a0f';
  ctx.fillRect(0, 0, canvas2d.width, canvas2d.height);

  const walkable = Array.isArray(scene.walkable) ? scene.walkable : [];
  for (let y = 0; y < gh; y++) {
    for (let x = 0; x < gw; x++) {
      const row = walkable[y] || [];
      const open = row.length ? !!row[x] : true;
      ctx.fillStyle = open ? '#1b2434' : '#0a0d13';
      ctx.fillRect(ox + x * cell, oy + y * cell, cell - 1, cell - 1);
    }
  }

  for (const door of (scene.doors || [])) {
    ctx.fillStyle = '#ffb74d';
    ctx.fillRect(
      ox + door.x * cell + 2,
      oy + door.y * cell + 2,
      Math.max(2, cell - 4),
      Math.max(2, cell - 4)
    );
  }

  // Layer order (REA pass-1 §5.1c; Owlbear SDK Layer vocabulary, PF2e
  // subset): MAP < GRID < DRAWING < PROP < CHARACTER < RULER < FOG. Props
  // and tokens share one draw pass sorted by layer, so a CHARACTER token
  // always paints over a PROP under it. Fog is drawn last, after this
  // pass (see drawFog) — never move the ruler pass after the fog call.
  const layered = [];
  for (const prop of (scene.props || [])) {
    layered.push({ layer: prop.layer || 'PROP', draw: () => drawProp2d(ctx, prop, ox, oy, cell) });
  }
  for (const token of (scene.tokens || [])) {
    layered.push({ layer: token.layer || 'CHARACTER', draw: () => drawToken2d(ctx, token, ox, oy, cell) });
  }
  layered.sort((a, b) => layerRank(a.layer) - layerRank(b.layer));
  for (const item of layered) item.draw();

  // Rulers (REA pass-1 §5.6b; Owlbear SDK Ruler vocabulary): line + distance
  // label, drawn after tokens and before the fog overlay.
  drawRulers(ctx, scene, ox, oy, cell);

  // Fog of war: polygon mask with holes (clean-room, REA pass-1 §5.3).
  // Drawn last so unrevealed tokens sit under the fog; the even-odd fill
  // leaves every cut hole (revealed area) transparent. A fog with no
  // polygons keeps the old density-only behavior: nothing is drawn.
  drawFog(ctx, scene, ox, oy, cell);

  ctx.strokeStyle = '#2a3142';
  ctx.lineWidth = 1;
  ctx.strokeRect(ox, oy, cell * gw, cell * gh);
}

const LAYER_ORDER = { MAP: 0, GRID: 1, DRAWING: 2, PROP: 3, CHARACTER: 4, RULER: 5, FOG: 6 };
function layerRank(layer) {
  const rank = LAYER_ORDER[String(layer || '').toUpperCase()];
  return rank === undefined ? 3 : rank;
}

function drawProp2d(ctx, prop, ox, oy, cell) {
  const cx = ox + prop.x * cell + cell / 2;
  const cy = oy + prop.y * cell + cell / 2;
  const half = Math.max(3, cell * 0.3);
  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(((Number(prop.rot) || 0) * Math.PI) / 180);
  ctx.fillStyle = '#8d6e63';
  ctx.fillRect(-half, -half, half * 2, half * 2);
  ctx.strokeStyle = '#d4af37';
  ctx.lineWidth = 1;
  ctx.strokeRect(-half, -half, half * 2, half * 2);
  ctx.restore();
  ctx.fillStyle = '#0b0d12';
  ctx.font = `${Math.max(7, Math.floor(cell * 0.3))}px ui-sans-serif`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText((prop.type || '?').slice(0, 1).toUpperCase(), cx, cy);
}

function drawToken2d(ctx, token, ox, oy, cell) {
  const cx = ox + token.x * cell + cell / 2;
  const cy = oy + token.y * cell + cell / 2;
  ctx.beginPath();
  ctx.fillStyle = tokenColor(token);
  ctx.arc(cx, cy, Math.max(3, cell * 0.32), 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = '#0b0d12';
  ctx.font = `${Math.max(7, Math.floor(cell * 0.34))}px ui-sans-serif`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText((token.name || '?').slice(0, 2).toUpperCase(), cx, cy);
  // Rotation tick: token.rotation is degrees clockwise, 0 = facing up.
  const rot = Number(token.rotation);
  if (Number.isFinite(rot) && rot !== 0) {
    const angle = (rot * Math.PI) / 180;
    const r = Math.max(3, cell * 0.32);
    ctx.strokeStyle = '#0b0d12';
    ctx.lineWidth = Math.max(1, cell * 0.06);
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.lineTo(cx + Math.sin(angle) * r, cy - Math.cos(angle) * r);
    ctx.stroke();
  }
}

// Distance math mirrors hub/app/agents/map_maker.py distance_cells.
function rulerDistanceCells(ruler, grid) {
  const dx = Math.abs((ruler.end?.x ?? 0) - (ruler.start?.x ?? 0));
  const dy = Math.abs((ruler.end?.y ?? 0) - (ruler.start?.y ?? 0));
  const measurement = String(ruler.measurement || grid?.measurement || 'alternating').toLowerCase();
  if (measurement === 'chebyshev') return Math.max(dx, dy);
  if (measurement === 'manhattan') return dx + dy;
  if (measurement === 'euclidean') return Math.hypot(dx, dy);
  const straight = Math.max(dx, dy) - Math.min(dx, dy);
  const diagonals = Math.min(dx, dy);
  return straight + Math.floor(diagonals / 2) * 3 + (diagonals % 2);
}

function drawRulers(ctx, scene, ox, oy, cell) {
  const rulers = Array.isArray(scene.rulers) ? scene.rulers : [];
  if (!rulers.length) return;
  const scale = parseFloat(String(scene.grid?.scale || '5ft')) || 5;
  for (const ruler of rulers) {
    const x0 = ox + (Number(ruler.start?.x ?? 0) + 0.5) * cell;
    const y0 = oy + (Number(ruler.start?.y ?? 0) + 0.5) * cell;
    const x1 = ox + (Number(ruler.end?.x ?? 0) + 0.5) * cell;
    const y1 = oy + (Number(ruler.end?.y ?? 0) + 0.5) * cell;
    ctx.save();
    ctx.strokeStyle = '#ffd54f';
    ctx.lineWidth = Math.max(1.5, cell * 0.06);
    if (String(ruler.style || 'FILLED').toUpperCase() === 'DASHED') {
      ctx.setLineDash([Math.max(4, cell * 0.25), Math.max(3, cell * 0.15)]);
    }
    ctx.beginPath();
    ctx.moveTo(x0, y0);
    ctx.lineTo(x1, y1);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = '#ffd54f';
    ctx.beginPath();
    ctx.arc(x0, y0, Math.max(2, cell * 0.08), 0, Math.PI * 2);
    ctx.fill();
    ctx.beginPath();
    ctx.arc(x1, y1, Math.max(2, cell * 0.08), 0, Math.PI * 2);
    ctx.fill();
    const cells = rulerDistanceCells(ruler, scene.grid);
    const feet = cells * scale;
    const fmt = (v) => (Number.isInteger(v) ? String(v) : v.toFixed(1));
    const label = `${fmt(feet)} ft (${fmt(cells)} cells)`;
    ctx.font = `${Math.max(9, Math.floor(cell * 0.32))}px ui-sans-serif`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'bottom';
    const lx = (x0 + x1) / 2;
    const ly = (y0 + y1) / 2 - 3;
    ctx.fillStyle = '#0b0d12';
    ctx.fillText(label, lx + 1, ly + 1);
    ctx.fillStyle = '#ffd54f';
    ctx.fillText(label, lx, ly);
    ctx.restore();
  }
}

function drawFog(ctx, scene, ox, oy, cell) {
  const fog = scene && scene.fog;
  const polygons = fog && Array.isArray(fog.polygons) ? fog.polygons : [];
  if (!polygons.length) return;
  const path = new Path2D();
  for (const poly of polygons) {
    const points = Array.isArray(poly.points) ? poly.points : [];
    if (points.length < 3) continue;
    traceRing(path, points, ox, oy, cell);
    for (const hole of (Array.isArray(poly.holes) ? poly.holes : [])) {
      if (Array.isArray(hole) && hole.length >= 3) traceRing(path, hole, ox, oy, cell);
    }
  }
  ctx.save();
  ctx.fillStyle = fog.color || '#0a0d14';
  ctx.globalAlpha = fog.filled === false ? 0 : 0.88;
  if (fog.filled !== false) ctx.fill(path, 'evenodd');
  if (fog.stroke_width > 0) {
    ctx.globalAlpha = 1;
    ctx.strokeStyle = fog.color || '#0a0d14';
    ctx.lineWidth = Math.max(1, Number(fog.stroke_width) || 1);
    ctx.stroke(path);
  }
  ctx.restore();
}

function traceRing(path, points, ox, oy, cell) {
  path.moveTo(ox + Number(points[0][0]) * cell, oy + Number(points[0][1]) * cell);
  for (let i = 1; i < points.length; i++) {
    path.lineTo(ox + Number(points[i][0]) * cell, oy + Number(points[i][1]) * cell);
  }
  path.closePath();
}

// ── 3D view ──────────────────────────────────────────────────────────
function initThree() {
  if (renderer) return;
  renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(mount.clientWidth || 640, mount.clientHeight || 420, false);
  mount.appendChild(renderer.domElement);

  threeScene = new THREE.Scene();
  threeScene.background = new THREE.Color(0x05070b);
  camera = new THREE.PerspectiveCamera(
    65,
    (mount.clientWidth || 640) / (mount.clientHeight || 420),
    0.05,
    60
  );
  threeScene.add(new THREE.AmbientLight(0xbfc7d8, 0.55));
  const lamp = new THREE.PointLight(0xffd27a, 1.15, 18, 2);
  lamp.position.set(1.5, 3.0, 1.5);
  threeScene.add(lamp);
  window.addEventListener('resize', onResize);
}

function onResize() {
  if (!renderer || !camera) return;
  const w = mount.clientWidth || 640;
  const h = mount.clientHeight || 420;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}

function clearGroup(group) {
  for (const child of [...group.children]) {
    group.remove(child);
    if (child.geometry) child.geometry.dispose();
    if (child.material) child.material.dispose();
  }
}

function renderStage3d(scene) {
  initThree();
  if (!scene || !scene.grid) return;
  let root = threeScene.getObjectByName('stage-root');
  if (!root) {
    root = new THREE.Group();
    root.name = 'stage-root';
    threeScene.add(root);
  }
  clearGroup(root);

  const tile = Number(scene.grid.tile_m || 1.5);
  const spawn = scene.spawn || {};
  const hero = (scene.tokens || []).find(t => t.kind === 'hero') || {};
  const cx = Number(hero.x ?? spawn.x ?? 1) + 0.5;
  const cy = Number(hero.y ?? spawn.y ?? 1) + 0.5;

  // The viewer stands in the character's current 5-ft square.
  camera.position.set(cx * tile, 1.65, cy * tile);
  const exit = scene.exit || spawn;
  camera.lookAt(
    (Number(exit.x ?? cx) + 0.5) * tile,
    1.1,
    (Number(exit.y ?? cy) + 0.5) * tile
  );

  // Local floor: only the patch visible from this square.
  const floorGeo = new THREE.PlaneGeometry(tile * 9, tile * 9, 9, 9);
  const floorMat = new THREE.MeshStandardMaterial({
    color: 0x1a2333,
    roughness: 0.95,
    metalness: 0.02,
    side: THREE.DoubleSide
  });
  const floor = new THREE.Mesh(floorGeo, floorMat);
  floor.rotation.x = -Math.PI / 2;
  floor.position.set(cx * tile, 0, cy * tile);
  root.add(floor);

  const grid = new THREE.GridHelper(tile * 9, 9, 0x33415a, 0x1f2a3d);
  grid.position.set(cx * tile, 0.01, cy * tile);
  root.add(grid);

  // Blocked cells near the viewer are wireframe only.
  const walkable = Array.isArray(scene.walkable) ? scene.walkable : [];
  for (let dy = -4; dy <= 4; dy++) {
    for (let dx = -4; dx <= 4; dx++) {
      const gx = Math.floor(cx) + dx;
      const gy = Math.floor(cy) + dy;
      const row = walkable[gy] || [];
      if (!row.length || row[gx]) continue;
      const box = new THREE.Mesh(
        new THREE.BoxGeometry(tile, 1.8, tile),
        new THREE.MeshBasicMaterial({ color: 0x3a4761, wireframe: true })
      );
      box.position.set((gx + 0.5) * tile, 0.9, (gy + 0.5) * tile);
      root.add(box);
    }
  }

  for (const token of (scene.tokens || [])) {
    const dx = Number(token.x) - cx;
    const dy = Number(token.y) - cy;
    if (Math.abs(dx) > 4 || Math.abs(dy) > 4) continue;
    const mat = new THREE.MeshStandardMaterial({
      color: tokenColor(token),
      roughness: 0.6
    });
    const body = new THREE.Mesh(
      new THREE.CylinderGeometry(tile * 0.22, tile * 0.3, tile * 0.9, 10),
      mat
    );
    body.position.set(
      (Number(token.x) + 0.5) * tile,
      tile * 0.45,
      (Number(token.y) + 0.5) * tile
    );
    root.add(body);
  }

  // Breadcrumb trail: wireframe only. The rest of the world is not built.
  const spawnPoint = scene.spawn || { x: cx - 0.5, y: cy - 0.5 };
  const exitPoint = scene.exit || spawnPoint;
  const points = [
    new THREE.Vector3(
      (Number(spawnPoint.x) + 0.5) * tile,
      0.05,
      (Number(spawnPoint.y) + 0.5) * tile
    ),
    new THREE.Vector3(
      (Number(exitPoint.x) + 0.5) * tile,
      0.05,
      (Number(exitPoint.y) + 0.5) * tile
    )
  ];
  const trail = new THREE.Line(
    new THREE.BufferGeometry().setFromPoints(points),
    new THREE.LineDashedMaterial({
      color: 0xd4af37,
      dashSize: 0.25,
      gapSize: 0.18
    })
  );
  trail.computeLineDistances();
  root.add(trail);

  renderer.render(threeScene, camera);
}

function setScene(scene, encounterId = null) {
  sceneData = scene;
  sceneEncounterId = encounterId;
  draw2d(scene);
  renderStage3d(scene);
  setStatus(
    `Scene: ${scene?.grid?.w || '?'} × ${scene?.grid?.h || '?'} grid, ` +
    `${(scene?.tokens || []).length} tokens.`
  );
}

// ── transport ────────────────────────────────────────────────────────
function connectStage() {
  const cid = campaignId();
  const previous = ws;
  ws = null;
  if (previous) { try { previous.close(); } catch (_) {} }
  const scheme = location.protocol === 'https:' ? 'wss' : 'ws';
  const key = apiKey();
  const url = `${scheme}://${location.host}/stream` +
    (key ? '?api_key=' + encodeURIComponent(key) : '');
  const socket = new WebSocket(url);
  ws = socket;
  socket.onopen = () => {
    if (ws !== socket) return;
    setStatus('Connected. Asking the GM for a turn…');
    socket.send(JSON.stringify({
      type: 'turn',
      campaign_id: cid,
      action: 'look around the current encounter',
      actor: 'player'
    }));
  };
  socket.onmessage = (event) => {
    if (ws !== socket) return;
    let data;
    try { data = JSON.parse(event.data); } catch (_) { return; }
    if (data.type === 'encounter_stage' && data.scene) {
      bus.emit('scene.full', { scene: data.scene, encounter_id: data.encounter_id ?? null });
    } else if (data.type === 'scene.patch' && Array.isArray(data.patches)) {
      bus.emit('scene.patch', { patches: data.patches, encounter_id: data.encounter_id ?? null });
    } else if (data.type === 'chunk' && data.text) {
      log(data.text);
    } else if (data.type === 'error') {
      setStatus('Hub error: ' + (data.message || 'unknown'));
    } else if (data.type === 'end') {
      setStatus('Turn complete.');
    }
  };
  socket.onerror = () => {
    if (ws === socket) setStatus('WebSocket error.');
  };
  socket.onclose = () => {
    if (ws !== socket) return;
    setStatus('Disconnected.');
    ws = null;
  };
}

async function fetchScene() {
  const cid = campaignId();
  const headers = { 'Content-Type': 'application/json' };
  const key = apiKey();
  if (key) headers['X-API-Key'] = key;
  setStatus('Fetching the current location scene…');
  try {
    const resp = await fetch('/map/generate', {
      method: 'POST',
      headers,
      body: JSON.stringify({
        prompt: 'current location encounter stage',
        grid_enabled: true,
        campaign_id: cid
      })
    });
    const body = await resp.json();
    if (!resp.ok) throw new Error(body.detail || ('HTTP ' + resp.status));
    if (body.scene) setScene(body.scene, body.encounter_id ?? null);
    else setStatus('No scene returned.');
  } catch (err) {
    setStatus('Fetch failed: ' + err.message);
  }
}

document.getElementById('connect').addEventListener('click', connectStage);
document.getElementById('fetch-scene').addEventListener('click', fetchScene);
draw2d(null);
initThree();
renderer.render(threeScene, camera);

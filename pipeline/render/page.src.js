import * as THREE from 'three';
import { TilesRenderer, WGS84_ELLIPSOID } from '3d-tiles-renderer';
import { GoogleCloudAuthPlugin, GLTFExtensionsPlugin } from '3d-tiles-renderer/plugins';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';

const sleep = ms => new Promise(r => setTimeout(r, ms));
let renderer, scene, camera, tiles, cfg, right, up, base;

window.setup = (config) => {
  cfg = config;
  const size = cfg.tileSizePx;
  const canvas = document.getElementById('c');
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1);
  renderer.setSize(size, size, false);
  canvas.style.width = canvas.style.height = size + 'px';
  renderer.setClearColor(0xffffff, 1);
  scene = new THREE.Scene();

  tiles = new TilesRenderer();
  tiles.registerPlugin(new GoogleCloudAuthPlugin({ apiToken: cfg.apiToken, autoRefreshToken: true }));
  const draco = new DRACOLoader().setDecoderPath('/draco/');
  tiles.registerPlugin(new GLTFExtensionsPlugin({ dracoLoader: draco }));
  tiles.errorTarget = cfg.errorTarget;

  // Læg scenen i en lokal ramme: X = øst, Y = nord, Z = op, origo i gitterets midtpunkt.
  const { lat, lon, height } = cfg.center;
  const enu = new THREE.Matrix4();
  WGS84_ELLIPSOID.getEastNorthUpFrame(lat * Math.PI / 180, lon * Math.PI / 180, height, enu);
  tiles.group.matrix.copy(enu).invert();
  tiles.group.matrix.decompose(tiles.group.position, tiles.group.quaternion, tiles.group.scale);
  scene.add(tiles.group);

  const w = cfg.tileGroundWidthM / 2;
  const dist = 4000;
  camera = new THREE.OrthographicCamera(-w, w, w, -w, 1, dist * 2);
  camera.up.set(0, 0, 1);
  const h = cfg.headingDeg * Math.PI / 180, e = cfg.elevationDeg * Math.PI / 180;
  const dir = new THREE.Vector3(Math.sin(h) * Math.cos(e), Math.cos(h) * Math.cos(e), -Math.sin(e));
  base = dir.clone().multiplyScalar(-dist);
  camera.position.copy(base);
  camera.lookAt(0, 0, 0);
  camera.updateMatrixWorld(true);
  right = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0);
  up = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 1);

  tiles.setCamera(camera);
  tiles.setResolutionFromRenderer(camera, renderer);
  window.__errors = [];
  tiles.addEventListener('load-error', ev => window.__errors.push(String(ev.error && ev.error.message || ev.error)));
  return true;
};

// Gengiv flisen (col,row); (0,0) er øverste venstre hjørne af gitteret.
window.renderTile = async (col, row, timeoutMs = 180000) => {
  const W = cfg.tileGroundWidthM;
  const cx = col - (cfg.cols - 1) / 2, cy = (cfg.rows - 1) / 2 - row;
  camera.position.copy(base).addScaledVector(right, cx * W).addScaledVector(up, cy * W);
  camera.updateMatrixWorld(true);
  const start = performance.now();
  let quiet = 0, frames = 0;
  while (performance.now() - start < timeoutMs) {
    tiles.update();
    renderer.render(scene, camera);
    frames++;
    const s = tiles.stats;
    const busy = s.downloading + s.parsing + (s.queued || 0);
    quiet = (busy === 0 && tiles.root && frames > 5) ? quiet + 1 : 0;
    if (quiet >= 15) break;
    await sleep(60);
  }
  renderer.render(scene, camera);
  return {
    png: renderer.domElement.toDataURL('image/png'),
    complete: quiet >= 15,
    visible: tiles.stats.visible,
    errors: window.__errors.splice(0),
    attribution: tiles.getAttributions().map(a => a.value).filter(Boolean),
  };
};

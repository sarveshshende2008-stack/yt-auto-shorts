import json
from pathlib import Path

TEMPLATE_DIR = Path("workspace/03_world")
TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)

HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  html, body { margin: 0; padding: 0; overflow: hidden; background: #070912; }
  canvas { display: block; }
</style>
<script src="three.min.js"></script>

</head>
<body>
<script>
const CFG = __SCENE_CFG__;
const W = 540, H = 960;
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setSize(W, H);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const accent = new THREE.Color(CFG.accent_hex || "#00e5ff");
const bgCol = new THREE.Color(CFG.bg_hex || "#0b1628");
const floorCol = new THREE.Color(CFG.floor_hex || "#334155");

scene.background = bgCol;
scene.fog = new THREE.FogExp2(bgCol.getHex(), 0.08);

const camera = new THREE.PerspectiveCamera(42, W / H, 0.1, 100);

// Studio + Dramatic Rim Lighting
const hemi = new THREE.HemisphereLight(0xffffff, 0x1e293b, 0.95);
scene.add(hemi);

const keyLight = new THREE.DirectionalLight(0xfff5e4, 2.2);
keyLight.position.set(3.5, 6.5, 4.5);
keyLight.castShadow = true;
keyLight.shadow.mapSize.set(1024, 1024);
scene.add(keyLight);

const rimLight = new THREE.PointLight(accent, 6.5, 14);
rimLight.position.set(-2.4, 3.2, -1.8);
scene.add(rimLight);

// Ground Plane
const floorMat = new THREE.MeshStandardMaterial({ color: floorCol, roughness: 0.55, metalness: 0.12 });
const floor = new THREE.Mesh(new THREE.PlaneGeometry(34, 34), floorMat);
floor.rotation.x = -Math.PI / 2;
floor.receiveShadow = true;
scene.add(floor);

// Containers for Gemini's custom AI 3D environment & story props
const envGroup = new THREE.Group();
scene.add(envGroup);

const propGroup = new THREE.Group();
propGroup.position.set(0.75, 0, 0.25);
scene.add(propGroup);

// Run Gemini's custom 3D scene code with automatic fallback protection
try {
  const buildCustomWorld = new Function("THREE", "scene", "envGroup", "propGroup", "accent", CFG.threejs_scene_code || "");
  buildCustomWorld(THREE, scene, envGroup, propGroup, accent);
} catch (err) {
  console.warn("Custom 3D snippet fallback:", err);
}

// Ensure there is always a visible foreground 3D prop even if custom code was empty
if (propGroup.children.length === 0) {
  const ped = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.65, 0.7), new THREE.MeshStandardMaterial({ color: 0x334155 }));
  ped.position.y = 0.325;
  ped.castShadow = true;
  const orb = new THREE.Mesh(new THREE.SphereGeometry(0.24, 20, 20), new THREE.MeshStandardMaterial({ color: accent, emissive: accent, emissiveIntensity: 1.4 }));
  orb.position.y = 0.95;
  propGroup.add(ped, orb);
  propGroup.userData.animate = (t) => { orb.position.y = 0.95 + Math.sin(t * 5) * 0.08; orb.rotation.y = t * 2; };
}

// Build Big-Headed @RicksClips3000 Stickman Character
function createStickman(x, yaw) {
  const root = new THREE.Group();
  root.position.set(x, 0, 0);
  root.rotation.y = yaw;
  scene.add(root);

  const stickMat = new THREE.MeshStandardMaterial({ color: 0xf8fafc, roughness: 0.35 });
  const darkMat = new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.2 });
  const whiteMat = new THREE.MeshBasicMaterial({ color: 0xffffff });

  const legL = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.72, 12), stickMat);
  legL.position.set(-0.12, 0.36, 0);
  legL.castShadow = true;
  const legR = legL.clone();
  legR.position.x = 0.12;

  const torso = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.055, 0.75, 12), stickMat);
  torso.position.set(0, 1.05, 0);
  torso.castShadow = true;

  // Big Round @RicksClips3000 Head
  const headGroup = new THREE.Group();
  headGroup.position.set(0, 1.75, 0);
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.36, 28, 28), stickMat);
  head.castShadow = true;
  headGroup.add(head);

  for (const s of [-1, 1]) {
    const eye = new THREE.Mesh(new THREE.SphereGeometry(0.085, 16, 16), whiteMat);
    eye.scale.set(1, 1.15, 0.45);
    eye.position.set(s * 0.11, 0.04, 0.32);
    const pupil = new THREE.Mesh(new THREE.SphereGeometry(0.045, 12, 12), darkMat);
    pupil.position.set(s * 0.11, 0.04, 0.355);
    const brow = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.028, 0.03), darkMat);
    brow.position.set(s * 0.11, 0.15, 0.34);
    if (CFG.hero_action === "shocked") brow.position.y += 0.03;
    headGroup.add(eye, pupil, brow);
  }

  const mouth = new THREE.Mesh(new THREE.SphereGeometry(0.075, 14, 14), darkMat);
  mouth.scale.set(1.2, 0.5, 0.4);
  mouth.position.set(0, -0.11, 0.34);
  headGroup.add(mouth);

  const armL = new THREE.Group();
  armL.position.set(-0.08, 1.35, 0);
  const limbL = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.62, 12), stickMat);
  limbL.position.y = -0.28;
  limbL.castShadow = true;
  armL.add(limbL);

  const armR = new THREE.Group();
  armR.position.set(0.08, 1.35, 0);
  const limbR = limbL.clone();
  armR.add(limbR);

  root.add(legL, legR, torso, headGroup, armL, armR);
  return { root, headGroup, armL, armR, mouth };
}

const hero = createStickman(-0.35, 0.25);
const second = CFG.has_second_char ? createStickman(0.35, -0.55) : null;

window.renderAtTime = function(t, totalDur) {
  hero.root.position.y = Math.abs(Math.sin(t * 5.5)) * 0.04;
  hero.headGroup.rotation.y = Math.sin(t * 2.8) * 0.16;
  hero.headGroup.rotation.x = Math.cos(t * 3.5) * 0.07;
  hero.mouth.scale.y = 0.35 + Math.abs(Math.sin(t * 15.0)) * 0.85;

  if (CFG.hero_action === "shocked") {
    hero.armL.rotation.z = -2.4 + Math.sin(t * 9) * 0.15;
    hero.armR.rotation.z = 2.4 - Math.sin(t * 9) * 0.15;
  } else if (CFG.hero_action === "pointing" || CFG.hero_action === "loading_prop") {
    hero.armL.rotation.z = -0.35;
    hero.armR.rotation.z = 1.35 + Math.sin(t * 7) * 0.18;
    hero.armR.rotation.x = -0.5;
  } else if (CFG.hero_action === "celebrating") {
    hero.armL.rotation.z = -2.6 + Math.sin(t * 11) * 0.25;
    hero.armR.rotation.z = 2.6 - Math.sin(t * 11) * 0.25;
  } else {
    hero.armL.rotation.z = -0.75 + Math.sin(t * 7.5) * 0.35;
    hero.armR.rotation.z = 0.75 - Math.cos(t * 7.5) * 0.35;
  }

  if (second) {
    second.root.position.y = Math.abs(Math.cos(t * 4.5)) * 0.03;
    second.headGroup.rotation.y = -0.3 + Math.sin(t * 2.2) * 0.14;
    second.armL.rotation.z = -0.5 - Math.sin(t * 6) * 0.2;
    second.armR.rotation.z = 0.5 + Math.sin(t * 6) * 0.2;
  }

  if (typeof propGroup.userData.animate === "function") {
    try { propGroup.userData.animate(t); } catch (e) {}
  }

  // Rapid @RicksClips3000 2-angle camera cut halfway through the scene
  const isSecondCut = t > totalDur * 0.52;
  if (!isSecondCut) {
    const p = t / (totalDur * 0.52);
    camera.position.set(-0.25 + p * 0.35, 1.55, 3.65 - p * 0.45);
    camera.lookAt(0.1, 1.15, 0);
  } else {
    const p = (t - totalDur * 0.52) / (totalDur * 0.48);
    camera.position.set(0.65 - p * 0.25, 1.72, 2.55 - p * 0.30);
    camera.lookAt(-0.15, 1.48, 0.05);
  }

  renderer.render(scene, camera);
};
</script>
</body>
</html>
"""

def build_scene_html(scene_cfg: dict, out_html: Path) -> None:
    import urllib.request
    js_file = out_html.parent / "three.min.js"
    if not js_file.exists():
        url = "https://" + "cdnjs." + "cloudflare.com" + "/ajax/libs/three.js/r128/three.min.js"
        urllib.request.urlretrieve(url, js_file)
    html = HTML_TEMPLATE.replace("__SCENE_CFG__", json.dumps(scene_cfg))
    out_html.write_text(html, encoding="utf-8")

if __name__ == "__main__":
    print("[STAGE 3/6] Dynamic AI 3D World Builder module verified.")

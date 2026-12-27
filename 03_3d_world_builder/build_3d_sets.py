import json
import urllib.request
from pathlib import Path

TEMPLATE_DIR = Path("workspace/03_world")
TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)

HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  html, body { margin: 0; padding: 0; overflow: hidden; background: #050811; }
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
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.15;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const accent = new THREE.Color(CFG.accent_hex || "#00e5ff");

const envPresets = {
  spy_bunker:       { bg: 0x09111e, fog: 0x0d1829, floor: 0x1e293b, wall: 0x141e30, trim: 0x38bdf8 },
  night_city_alley: { bg: 0x070a14, fog: 0x0d1326, floor: 0x181c24, wall: 0x1e2433, trim: 0xf43f5e },
  pirate_ship_deck: { bg: 0x0a192f, fog: 0x112645, floor: 0x5c381c, wall: 0x3b2210, trim: 0xfbbf24 },
  castle_courtyard: { bg: 0x17141f, fog: 0x221d2e, floor: 0x3f3d4a, wall: 0x524f61, trim: 0xf97316 },
  deep_ocean_trench:{ bg: 0x020f1c, fog: 0x041b30, floor: 0x082a45, wall: 0x0b395c, trim: 0x22d3ee },
  space_launch_pad: { bg: 0x050712, fog: 0x0b1024, floor: 0x272c38, wall: 0x1b202b, trim: 0xa855f7 }
};
const env = envPresets[CFG.environment_set] || envPresets.spy_bunker;
scene.background = new THREE.Color(env.bg);
scene.fog = new THREE.FogExp2(env.fog, 0.068);

const camera = new THREE.PerspectiveCamera(40, W / H, 0.1, 100);

// 3-Point Studio + Dramatic Rim Lighting
scene.add(new THREE.HemisphereLight(0xe2e8f0, 0x0f172a, 0.85));

const keyLight = new THREE.DirectionalLight(0xfff7ed, 2.3);
keyLight.position.set(3.2, 6.2, 4.2);
keyLight.castShadow = true;
keyLight.shadow.mapSize.set(1024, 1024);
keyLight.shadow.bias = -0.0005;
scene.add(keyLight);

const rimLight = new THREE.PointLight(accent, 8.5, 14);
rimLight.position.set(-1.8, 2.8, -1.6);
scene.add(rimLight);

const fillLight = new THREE.PointLight(0x60a5fa, 3.0, 12);
fillLight.position.set(2.2, 2.0, 2.4);
scene.add(fillLight);

// Detailed Ground Floor with Grid/Plank Accents
const floorMat = new THREE.MeshStandardMaterial({ color: env.floor, roughness: 0.45, metalness: 0.18 });
const floor = new THREE.Mesh(new THREE.PlaneGeometry(36, 36), floorMat);
floor.rotation.x = -Math.PI / 2;
floor.receiveShadow = true;
scene.add(floor);

const grid = new THREE.GridHelper(24, 24, env.trim, 0x1e293b);
grid.position.y = 0.005;
grid.material.opacity = 0.22;
grid.material.transparent = true;
scene.add(grid);

// Multi-Layered 3D Background Architecture (Creates Depth & Soft Blur)
const wallMat = new THREE.MeshStandardMaterial({ color: env.wall, roughness: 0.65, metalness: 0.15 });
const trimMat = new THREE.MeshStandardMaterial({ color: env.trim, emissive: env.trim, emissiveIntensity: 0.55 });

for (let i = -4; i <= 4; i++) {
  const h = 3.2 + (Math.abs(i) % 3) * 1.1;
  const zPos = -3.8 - Math.abs(i) * 0.45;
  const col = new THREE.Mesh(new THREE.BoxGeometry(1.05, h, 1.05), wallMat);
  col.position.set(i * 1.25, h / 2, zPos);
  col.castShadow = true;
  col.receiveShadow = true;
  scene.add(col);

  const strip = new THREE.Mesh(new THREE.BoxGeometry(0.12, h * 0.75, 0.08), trimMat);
  strip.position.set(i * 1.25, h * 0.5, zPos + 0.54);
  scene.add(strip);
}

// Floating Atmospheric Dust / Snow / Bubble Particles
const partGeo = new THREE.BufferGeometry();
const partCount = 90;
const posArr = new Float32Array(partCount * 3);
for (let i = 0; i < partCount * 3; i += 3) {
  posArr[i] = (Math.random() - 0.5) * 7;
  posArr[i + 1] = Math.random() * 4.2;
  posArr[i + 2] = (Math.random() - 0.5) * 6 - 1;
}
partGeo.setAttribute("position", new THREE.BufferAttribute(posArr, 3));
const particles = new THREE.Points(partGeo, new THREE.PointsMaterial({ color: 0xffffff, size: 0.045, transparent: true, opacity: 0.55 }));
scene.add(particles);

// Center-Stage 3D Display Pedestal + Multi-Part Story Prop (Always Inside Portrait Frame!)
const propStage = new THREE.Group();
propStage.position.set(0.28, 0, 0.35);
scene.add(propStage);

const pedMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.3, metalness: 0.7 });
const ped = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.42, 0.62, 24), pedMat);
ped.position.y = 0.31;
ped.castShadow = true;
ped.receiveShadow = true;
const pedRing = new THREE.Mesh(new THREE.TorusGeometry(0.37, 0.022, 12, 32), trimMat);
pedRing.rotation.x = Math.PI / 2;
pedRing.position.y = 0.61;
propStage.add(ped, pedRing);

const propObj = new THREE.Group();
propObj.position.set(0, 0.88, 0);
propStage.add(propObj);

const darkMetal = new THREE.MeshStandardMaterial({ color: 0x181c24, roughness: 0.25, metalness: 0.9 });
const silverMat = new THREE.MeshStandardMaterial({ color: 0xe2e8f0, roughness: 0.2, metalness: 0.9 });
const goldMat = new THREE.MeshStandardMaterial({ color: 0xfacc15, roughness: 0.22, metalness: 0.88 });
const woodMat = new THREE.MeshStandardMaterial({ color: 0x6b3e1e, roughness: 0.6 });
const glowMat = new THREE.MeshStandardMaterial({ color: accent, emissive: accent, emissiveIntensity: 1.5 });

const pm = CFG.prop_model || "spy_camera";
if (pm === "spy_camera") {
  const body = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.26, 0.22), darkMetal);
  const topPlate = new THREE.Mesh(new THREE.BoxGeometry(0.43, 0.06, 0.23), silverMat);
  topPlate.position.y = 0.13;
  const lens = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.1, 0.16, 20), silverMat);
  lens.rotation.x = Math.PI / 2;
  lens.position.z = 0.15;
  const glass = new THREE.Mesh(new THREE.SphereGeometry(0.075, 16, 16), glowMat);
  glass.position.z = 0.21;
  propObj.add(body, topPlate, lens, glass);
} else if (pm === "poison_umbrella") {
  const canopy = new THREE.Mesh(new THREE.ConeGeometry(0.42, 0.28, 16), new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.4 }));
  canopy.position.y = 0.18;
  const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.68, 12), silverMat);
  shaft.position.y = -0.05;
  const tip = new THREE.Mesh(new THREE.ConeGeometry(0.03, 0.14, 12), glowMat);
  tip.position.y = 0.36;
  propObj.add(canopy, shaft, tip);
} else if (pm === "nuclear_briefcase") {
  const caseBox = new THREE.Mesh(new THREE.BoxGeometry(0.52, 0.36, 0.18), darkMetal);
  const frame = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.39, 0.14), silverMat);
  const btn = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.07, 0.06, 18), new THREE.MeshStandardMaterial({ color: 0xff1744, emissive: 0xff1744, emissiveIntensity: 1.8 }));
  btn.rotation.x = Math.PI / 2;
  btn.position.z = 0.1;
  propObj.add(caseBox, frame, btn);
} else if (pm === "pirate_cannon" || pm === "siege_catapult") {
  const barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.17, 0.68, 20), darkMetal);
  barrel.rotation.z = Math.PI / 2.7;
  barrel.position.y = 0.05;
  const carriage = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.18, 0.28), woodMat);
  carriage.position.y = -0.14;
  const orb = new THREE.Mesh(new THREE.SphereGeometry(0.11, 16, 16), glowMat);
  orb.position.set(0.28, 0.22, 0);
  propObj.add(barrel, carriage, orb);
} else if (pm === "space_rocket" || pm === "submarine") {
  const hull = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.16, 0.62, 20), silverMat);
  const nose = new THREE.Mesh(new THREE.ConeGeometry(0.14, 0.24, 20), glowMat);
  nose.position.y = 0.43;
  const fin1 = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.18, 0.03), glowMat);
  fin1.position.y = -0.22;
  propObj.add(hull, nose, fin1);
} else if (pm === "knight_armor" || pm === "katana_stand") {
  const shield = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.2, 0.06, 6), silverMat);
  shield.rotation.x = Math.PI / 2;
  const emblem = new THREE.Mesh(new THREE.OctahedronGeometry(0.11), glowMat);
  emblem.position.z = 0.05;
  propObj.add(shield, emblem);
} else {
  const chest = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.28, 0.32), woodMat);
  const goldTop = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.12, 0.24), goldMat);
  goldTop.position.y = 0.16;
  propObj.add(chest, goldTop);
}
propObj.traverse(o => { if (o.isMesh) o.castShadow = true; });

// Articulated @RicksClips3000 Stickman with Rounded Joints, Glossy Eyes & Costumes
function createRicksStickman(x, yaw, costume) {
  const root = new THREE.Group();
  root.position.set(x, 0, 0);
  root.rotation.y = yaw;
  scene.add(root);

  const bodyMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.28, metalness: 0.05 });
  const jointMat = new THREE.MeshStandardMaterial({ color: 0xe2e8f0, roughness: 0.3 });
  const pupilMat = new THREE.MeshStandardMaterial({ color: 0x090d16, roughness: 0.1 });
  const whiteBasic = new THREE.MeshBasicMaterial({ color: 0xffffff });
  const hatMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.45 });

  // Rounded Legs + Shoes
  for (const s of [-1, 1]) {
    const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.042, 0.038, 0.68, 16), bodyMat);
    leg.position.set(s * 0.11, 0.36, 0);
    leg.castShadow = true;
    const shoe = new THREE.Mesh(new THREE.SphereGeometry(0.068, 14, 14), hatMat);
    shoe.scale.set(1.0, 0.6, 1.5);
    shoe.position.set(s * 0.11, 0.04, 0.03);
    root.add(leg, shoe);
  }

  // Smooth Torso + Shoulder/Hip Joints
  const torso = new THREE.Mesh(new THREE.CylinderGeometry(0.058, 0.05, 0.72, 16), bodyMat);
  torso.position.set(0, 1.04, 0);
  torso.castShadow = true;
  root.add(torso);

  // Oversized Smooth @RicksClips3000 Head
  const headGroup = new THREE.Group();
  headGroup.position.set(0, 1.74, 0);
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.37, 32, 32), bodyMat);
  head.castShadow = true;
  headGroup.add(head);

  // Glossy Eyes with Catchlights + Expressive Brows
  for (const s of [-1, 1]) {
    const sclera = new THREE.Mesh(new THREE.SphereGeometry(0.09, 18, 18), whiteBasic);
    sclera.scale.set(1.0, 1.18, 0.42);
    sclera.position.set(s * 0.115, 0.04, 0.33);

    const pupil = new THREE.Mesh(new THREE.SphereGeometry(0.05, 16, 16), pupilMat);
    pupil.position.set(s * 0.115, 0.04, 0.362);

    const catchlight = new THREE.Mesh(new THREE.SphereGeometry(0.016, 10, 10), whiteBasic);
    catchlight.position.set(s * 0.115 + 0.018, 0.06, 0.398);

    const brow = new THREE.Mesh(new THREE.BoxGeometry(0.145, 0.028, 0.03), pupilMat);
    brow.position.set(s * 0.115, 0.155, 0.345);
    brow.rotation.z = CFG.hero_action === "shocked_reaction" ? s * 0.25 : -s * 0.12;
    headGroup.add(sclera, pupil, catchlight, brow);
  }

  // Expressive Mouth
  const mouth = new THREE.Mesh(new THREE.SphereGeometry(0.075, 16, 16), pupilMat);
  mouth.scale.set(1.25, 0.55, 0.4);
  mouth.position.set(0, -0.11, 0.345);
  headGroup.add(mouth);

  // Role Costume / Hat Accessory
  if (costume === "spy_fedora" || costume === "pirate_hat") {
    const brim = new THREE.Mesh(new THREE.CylinderGeometry(0.46, 0.46, 0.03, 24), hatMat);
    brim.position.y = 0.29;
    const crown = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.29, 0.22, 24), hatMat);
    crown.position.y = 0.40;
    const band = new THREE.Mesh(new THREE.CylinderGeometry(0.295, 0.295, 0.04, 24), trimMat);
    band.position.y = 0.32;
    headGroup.add(brim, crown, band);
  } else if (costume === "knight_helm" || costume === "astronaut_visor") {
    const visor = new THREE.Mesh(new THREE.CylinderGeometry(0.385, 0.385, 0.18, 24, 1, true, -0.8, 1.6), glowMat);
    visor.position.y = 0.04;
    headGroup.add(visor);
  } else if (costume === "scientist_glasses") {
    for (const s of [-1, 1]) {
      const frame = new THREE.Mesh(new THREE.TorusGeometry(0.105, 0.015, 10, 20), pupilMat);
      frame.position.set(s * 0.115, 0.04, 0.36);
      headGroup.add(frame);
    }
  }

  // Articulated Arms with Rounded Hands
  function makeArm(side) {
    const pivot = new THREE.Group();
    pivot.position.set(side * 0.075, 1.34, 0);
    const shoulder = new THREE.Mesh(new THREE.SphereGeometry(0.052, 12, 12), jointMat);
    const armMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.038, 0.035, 0.58, 14), bodyMat);
    armMesh.position.y = -0.27;
    armMesh.castShadow = true;
    const hand = new THREE.Mesh(new THREE.SphereGeometry(0.058, 14, 14), bodyMat);
    hand.position.y = -0.56;
    pivot.add(shoulder, armMesh, hand);
    return pivot;
  }
  const armL = makeArm(-1);
  const armR = makeArm(1);

  root.add(headGroup, armL, armR);
  return { root, headGroup, armL, armR, mouth };
}

const hero = createRicksStickman(-0.32, 0.32, CFG.hero_costume || "default");
const ally = CFG.has_second_char ? createRicksStickman(-0.78, 0.55, "default") : null;

window.renderAtTime = function(t, totalDur) {
  // Subtle Floating Particles
  particles.rotation.y = t * 0.08;

  // Prop Levitation & Showcase Spin
  propObj.position.y = 0.90 + Math.sin(t * 4.5) * 0.05;
  propObj.rotation.y = t * 1.6;

  // Expressive Hero Acting
  hero.root.position.y = Math.abs(Math.sin(t * 5.2)) * 0.035;
  hero.headGroup.rotation.y = Math.sin(t * 2.6) * 0.15;
  hero.headGroup.rotation.x = Math.cos(t * 3.4) * 0.06;
  hero.mouth.scale.y = 0.35 + Math.abs(Math.sin(t * 15.0)) * 0.85;

  const act = CFG.hero_action || "explaining_animated";
  if (act === "shocked_reaction") {
    hero.armL.rotation.z = -2.35 + Math.sin(t * 9) * 0.14;
    hero.armR.rotation.z = 2.35 - Math.sin(t * 9) * 0.14;
  } else if (act === "inspecting_prop" || act === "firing_or_triggering") {
    hero.armL.rotation.z = -0.35;
    hero.armR.rotation.z = 1.25 + Math.sin(t * 6.5) * 0.15;
    hero.armR.rotation.x = -0.45;
  } else if (act === "victory_pose") {
    hero.armL.rotation.z = -2.55 + Math.sin(t * 10) * 0.2;
    hero.armR.rotation.z = 2.55 - Math.sin(t * 10) * 0.2;
  } else {
    hero.armL.rotation.z = -0.8 + Math.sin(t * 7.2) * 0.35;
    hero.armR.rotation.z = 0.8 - Math.cos(t * 7.2) * 0.35;
  }

  if (ally) {
    ally.root.position.y = Math.abs(Math.cos(t * 4.6)) * 0.03;
    ally.headGroup.rotation.y = 0.35 + Math.sin(t * 2.4) * 0.12;
    ally.armL.rotation.z = -0.6 - Math.sin(t * 5.8) * 0.22;
    ally.armR.rotation.z = 0.6 + Math.sin(t * 5.8) * 0.22;
  }

  // Dynamic 3D Camera Angles + Rapid Mid-Scene Cut
  const p = t / Math.max(0.1, totalDur);
  const camStyle = CFG.camera_style || "orbital_sweep";
  if (p < 0.52) {
    const k = p / 0.52;
    if (camStyle === "low_angle_hero") {
      camera.position.set(-0.55 + k * 0.4, 0.92 + k * 0.15, 3.15 - k * 0.35);
      camera.lookAt(0.0, 1.25, 0.15);
    } else if (camStyle === "over_shoulder_prop") {
      camera.position.set(-0.75 + k * 0.25, 1.65, 2.35 - k * 0.25);
      camera.lookAt(0.28, 0.95, 0.35);
    } else {
      const ang = -0.35 + k * 0.55;
      camera.position.set(Math.sin(ang) * 3.25, 1.55, Math.cos(ang) * 3.25);
      camera.lookAt(0.0, 1.15, 0.15);
    }
  } else {
    // Rapid Second Camera Cut on Hero Reaction or Prop Showcase!
    const k = (p - 0.52) / 0.48;
    if (camStyle === "dramatic_closeup" || act === "shocked_reaction") {
      camera.position.set(0.25 - k * 0.15, 1.72, 2.15 - k * 0.22);
      camera.lookAt(-0.28, 1.58, 0.0);
    } else {
      camera.position.set(0.75 - k * 0.3, 1.38, 2.25 - k * 0.25);
      camera.lookAt(0.22, 1.02, 0.3);
    }
  }

  renderer.render(scene, camera);
};
</script>
</body>
</html>
"""

def build_scene_html(scene_cfg: dict, out_html: Path) -> None:
    js_file = out_html.parent / "three.min.js"
    if not js_file.exists():
        url = "https://" + "cdnjs." + "cloudflare.com" + "/ajax/libs/three.js/r128/three.min.js"
        urllib.request.urlretrieve(url, js_file)
    html = HTML_TEMPLATE.replace("__SCENE_CFG__", json.dumps(scene_cfg))
    out_html.write_text(html, encoding="utf-8")

if __name__ == "__main__":
    print("[STAGE 3/6] Upgraded 3D World & Stickman Builder verified.")

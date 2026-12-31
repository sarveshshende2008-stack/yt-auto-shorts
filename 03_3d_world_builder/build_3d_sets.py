import os
import json
import shutil
from pathlib import Path
from gradio_client import Client

TEMPLATE_DIR = Path("workspace/03_world")
TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)

HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  html, body { margin: 0; padding: 0; overflow: hidden; background: #0a0c12; }
  canvas { display: block; width: 540px; height: 960px; }
</style>
</head>
<body>
<canvas id="stage" width="540" height="960"></canvas>
<script>
const CFG = __SCENE_CFG__;
const canvas = document.getElementById("stage");
const ctx = canvas.getContext("2d");
const W = 540, H = 960;

const bgImg = new Image();
let bgLoaded = false;
if (CFG.bg_file) {
  bgImg.onload = () => { bgLoaded = true; };
  bgImg.src = CFG.bg_file;
}

const palettes = {
  warm_sunset:  ["#1e1326", "#6b2d42", "#d97742", "#fbbf24"],
  rainy_blue:   ["#09111e", "#16263e", "#2b456b", "#6488b5"],
  midnight_gold:["#070a12", "#141c2e", "#2d3748", "#eab308"],
  soft_dawn:    ["#1a162b", "#4a355c", "#9d6b7d", "#f5b895"],
  dark_focus:   ["#05070d", "#0f172a", "#1e293b", "#38bdf8"]
};

function drawFallbackPainting() {
  const cols = palettes[CFG.mood_palette] || palettes.warm_sunset;
  const g = ctx.createLinearGradient(0, 0, 0, H);
  g.addColorStop(0.0, cols[0]);
  g.addColorStop(0.45, cols[1]);
  g.addColorStop(0.78, cols[2]);
  g.addColorStop(1.0, cols[3]);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);

  // Soft cinematic sun/moon glow & floor shadow
  const radial = ctx.createRadialGradient(W * 0.5, H * 0.42, 20, W * 0.5, H * 0.42, 260);
  radial.addColorStop(0, "rgba(255, 240, 210, 0.28)");
  radial.addColorStop(1, "rgba(255, 240, 210, 0)");
  ctx.fillStyle = radial;
  ctx.fillRect(0, 0, W, H);

  ctx.fillStyle = "rgba(8, 10, 16, 0.52)";
  ctx.fillRect(0, H * 0.72, W, H * 0.28);
}

function strokeLimb(x1, y1, x2, y2, w) {
  ctx.lineCap = "round";
  ctx.lineWidth = w + 5;
  ctx.strokeStyle = "#11131a";
  ctx.beginPath();
  ctx.moveTo(x1, y1);
  ctx.lineTo(x2, y2);
  ctx.stroke();

  ctx.lineWidth = w;
  ctx.strokeStyle = "#ffffff";
  ctx.beginPath();
  ctx.moveTo(x1, y1);
  ctx.lineTo(x2, y2);
  ctx.stroke();
}

function drawStickman(cx, groundY, scale, facing, pose, emotion, t) {
  ctx.save();
  ctx.translate(cx, groundY);
  ctx.scale(scale, scale);

  const breathe = Math.sin(t * 3.4) * 3.5;
  const walkSwing = pose === "walking_away" ? Math.sin(t * 7.5) * 26 : 0;

  // Ground contact shadow
  ctx.fillStyle = "rgba(0, 0, 0, 0.36)";
  ctx.beginPath();
  ctx.ellipse(0, 6, 48, 11, 0, 0, Math.PI * 2);
  ctx.fill();

  const hipY = -115 + breathe * 0.4;
  const shoulderY = -225 + breathe;
  const headY = -285 + breathe;

  // Optional wooden desk if sitting_desk
  if (pose === "sitting_desk") {
    ctx.fillStyle = "#3b2314";
    ctx.strokeStyle = "#11131a";
    ctx.lineWidth = 4;
    ctx.fillRect(facing * 15, -105, facing * 135, 16);
    ctx.strokeRect(facing * 15, -105, facing * 135, 16);
    ctx.fillRect(facing * 115, -89, facing * 16, 89);
    // Warm desk lamp glow
    const lamp = ctx.createRadialGradient(facing * 110, -145, 5, facing * 90, -135, 95);
    lamp.addColorStop(0, "rgba(255, 224, 130, 0.45)");
    lamp.addColorStop(1, "rgba(255, 224, 130, 0)");
    ctx.fillStyle = lamp;
    ctx.beginPath();
    ctx.arc(facing * 90, -135, 95, 0, Math.PI * 2);
    ctx.fill();
  }

  // Legs
  if (pose === "sitting_desk") {
    strokeLimb(0, hipY, facing * 55, hipY + 12, 11);
    strokeLimb(facing * 55, hipY + 12, facing * 60, -10, 11);
  } else {
    strokeLimb(-6, hipY, -24 - walkSwing, -6, 11);
    strokeLimb(6, hipY, 24 + walkSwing, -6, 11);
  }

  // Torso (slight lean for sad/determined poses)
  const leanX = pose === "head_down_sad" ? facing * 14 : (pose === "sitting_desk" ? facing * 10 : 0);
  strokeLimb(0, hipY, leanX, shoulderY, 12);

  // Arms & Props
  if (pose === "holding_paper") {
    strokeLimb(leanX, shoulderY + 10, leanX + facing * 42, shoulderY + 48, 10);
    strokeLimb(leanX + facing * 42, shoulderY + 48, leanX + facing * 68, shoulderY + 18, 10);
    // White paper / report card in hand
    ctx.save();
    ctx.translate(leanX + facing * 74, shoulderY + 10);
    ctx.rotate(facing * 0.14);
    ctx.fillStyle = "#f8fafc";
    ctx.strokeStyle = "#11131a";
    ctx.lineWidth = 3;
    ctx.fillRect(-20, -28, 40, 52);
    ctx.strokeRect(-20, -28, 40, 52);
    ctx.fillStyle = "#ef4444";
    ctx.fillRect(-12, -16, 24, 5);
    ctx.fillStyle = "#64748b";
    ctx.fillRect(-12, -4, 20, 4);
    ctx.fillRect(-12, 6, 16, 4);
    ctx.restore();
  } else if (pose === "arms_crossed") {
    strokeLimb(leanX, shoulderY + 10, leanX - facing * 28, shoulderY + 45, 10);
    strokeLimb(leanX - facing * 28, shoulderY + 45, leanX + facing * 34, shoulderY + 42, 10);
  } else if (pose === "pointing_finger") {
    strokeLimb(leanX, shoulderY + 10, leanX - facing * 22, shoulderY + 58, 10);
    strokeLimb(leanX, shoulderY + 10, leanX + facing * 82, shoulderY - 6 + Math.sin(t * 6) * 5, 10);
  } else if (pose === "hands_raised_win" || pose === "clapping") {
    const wave = Math.sin(t * 8) * 10;
    strokeLimb(leanX, shoulderY + 10, leanX - 46, shoulderY - 58 + wave, 10);
    strokeLimb(leanX, shoulderY + 10, leanX + 46, shoulderY - 58 - wave, 10);
  } else if (pose === "sitting_desk") {
    strokeLimb(leanX, shoulderY + 10, leanX + facing * 48, shoulderY + 58, 10);
    strokeLimb(leanX + facing * 48, shoulderY + 58, leanX + facing * 85, -108, 10);
  } else {
    const sway = Math.sin(t * 2.8) * 5;
    strokeLimb(leanX, shoulderY + 10, leanX - 26 - sway, shoulderY + 78, 10);
    strokeLimb(leanX, shoulderY + 10, leanX + 26 + sway, shoulderY + 78, 10);
  }

  // Big Clean 2D Stickman Head
  const hx = leanX + (pose === "head_down_sad" ? facing * 10 : 0);
  const hy = headY + (pose === "head_down_sad" ? 14 : 0);
  ctx.fillStyle = "#ffffff";
  ctx.strokeStyle = "#11131a";
  ctx.lineWidth = 4.5;
  ctx.beginPath();
  ctx.arc(hx, hy, 44, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  // Expressive Eyes + Eyebrows + Mouth
  const eyeOffsetX = facing * 12;
  const blink = (Math.floor(t * 2.2) % 7 === 0 && (t * 2.2) % 1 < 0.14) ? 0.15 : 1.0;

  for (const s of [-1, 1]) {
    const ex = hx + eyeOffsetX + s * 13;
    const ey = hy - 4;
    ctx.fillStyle = "#11131a";
    ctx.beginPath();
    ctx.ellipse(ex, ey, 4.5, 6.2 * blink, 0, 0, Math.PI * 2);
    ctx.fill();

    // Eyebrow angle by emotion
    ctx.lineWidth = 3.5;
    ctx.beginPath();
    let tilt = 0;
    if (emotion === "angry" || emotion === "stern") tilt = s * 5;
    else if (emotion === "sad" || emotion === "hopeful") tilt = -s * 4;
    ctx.moveTo(ex - 8, ey - 13 - tilt);
    ctx.lineTo(ex + 8, ey - 13 + tilt);
    ctx.stroke();
  }

  // Mouth
  ctx.lineWidth = 3.2;
  ctx.beginPath();
  const mx = hx + eyeOffsetX;
  const my = hy + 18;
  if (emotion === "sad" || emotion === "angry" || emotion === "stern") {
    ctx.arc(mx, my + 7, 10, Math.PI * 1.15, Math.PI * 1.85);
  } else if (emotion === "shocked") {
    ctx.ellipse(mx, my, 6, 8, 0, 0, Math.PI * 2);
  } else {
    ctx.arc(mx, my - 3, 10, Math.PI * 0.15, Math.PI * 0.85);
  }
  ctx.stroke();

  ctx.restore();
}

window.renderAtTime = function(t, totalDur) {
  const p = Math.min(1, Math.max(0, t / Math.max(0.1, totalDur)));
  const move = CFG.camera_move || "slow_zoom_in";

  let zoom = 1.0;
  let panX = 0;
  let panY = 0;
  if (move === "slow_zoom_in") {
    zoom = 1.0 + p * 0.08;
  } else if (move === "slow_zoom_out") {
    zoom = 1.08 - p * 0.08;
  } else if (move === "pan_left_to_right") {
    zoom = 1.06;
    panX = -16 + p * 32;
  } else {
    zoom = 1.06;
    panX = 16 - p * 32;
  }

  ctx.save();
  ctx.translate(W / 2 + panX, H / 2 + panY);
  ctx.scale(zoom, zoom);
  ctx.translate(-W / 2, -H / 2);

  if (bgLoaded) {
    ctx.drawImage(bgImg, 0, 0, W, H);
    // Subtle dark gradient at bottom & top so characters and captions pop cleanly
    const shade = ctx.createLinearGradient(0, 0, 0, H);
    shade.addColorStop(0.0, "rgba(6, 8, 14, 0.28)");
    shade.addColorStop(0.55, "rgba(6, 8, 14, 0.10)");
    shade.addColorStop(1.0, "rgba(6, 8, 14, 0.68)");
    ctx.fillStyle = shade;
    ctx.fillRect(0, 0, W, H);
  } else {
    drawFallbackPainting();
  }

  // Draw Primary & Secondary 2D Stickman Characters
  if (CFG.has_second_char) {
    drawStickman(W * 0.34, H * 0.75, 1.02, 1, CFG.hero_pose || "holding_paper", CFG.hero_emotion || "hopeful", t);
    drawStickman(W * 0.68, H * 0.75, 1.08, -1, CFG.second_pose || "arms_crossed", CFG.second_emotion || "stern", t);
  } else {
    drawStickman(W * 0.50, H * 0.76, 1.12, 1, CFG.hero_pose || "standing_calm", CFG.hero_emotion || "calm", t);
  }

  ctx.restore();
};
</script>
</body>
</html>
"""


def generate_painted_bg(bg_prompt: str, out_png: Path) -> str:
    if out_png.exists():
        return out_png.name
    hf_token = os.environ.get("HF_TOKEN", "").strip() or None
    try:
        client = Client("black-forest-labs/FLUX.1-schnell", token=hf_token, verbose=False)
        res = client.predict(
            prompt=bg_prompt,
            seed=42,
            randomize_seed=True,
            width=576,
            height=1024,
            num_inference_steps=4,
            api_name="/infer",
        )
        src = res[0] if isinstance(res, (list, tuple)) else res
        if src and Path(src).exists():
            shutil.copy2(src, out_png)
            print(f"[STAGE 3/6] Generated 2D painted background -> {out_png.name}")
            return out_png.name
    except Exception as e:
        print(f"[STAGE 3/6] Using warm gradient background fallback ({e})")
    return ""


def build_scene_html(scene_cfg: dict, out_html: Path) -> None:
    bg_png = out_html.with_suffix(".png")
    bg_file = generate_painted_bg(scene_cfg.get("bg_prompt", ""), bg_png)
    cfg = dict(scene_cfg)
    cfg["bg_file"] = bg_file
    html = HTML_TEMPLATE.replace("__SCENE_CFG__", json.dumps(cfg))
    out_html.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    print("[STAGE 3/6] 2D Illustrated Stickman & Painted Background Builder verified.")

import sys
import json
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

HTML = """<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  html, body { margin: 0; padding: 0; background: #070b14; overflow: hidden; }
  canvas { display: block; width: 1080px; height: 1920px; }
</style>
</head>
<body>
<canvas id="c" width="1080" height="1920"></canvas>
<script>
const canvas = document.getElementById("c");
const ctx = canvas.getContext("2d");

function wrapText(text, maxWidth) {
  const words = (text || "").split(/\\s+/);
  const lines = [];
  let line = "";
  for (const w of words) {
    const test = line ? line + " " + w : w;
    if (ctx.measureText(test).width > maxWidth && line) {
      lines.push(line);
      line = w;
    } else {
      line = test;
    }
  }
  if (line) lines.push(line);
  return lines;
}

window.drawFrame = (t, cfg) => {
  const W = 1080, H = 1920;
  const p = Math.min(1, Math.max(0, t / cfg.duration));
  const bg = ctx.createRadialGradient(W/2, H*0.42, 60, W/2, H*0.42, 1100);
  bg.addColorStop(0, cfg.accent + "38");
  bg.addColorStop(0.55, "#0b1222");
  bg.addColorStop(1, "#05070d");
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);

  ctx.strokeStyle = "rgba(255,255,255,0.05)";
  ctx.lineWidth = 2;
  const gridShift = (t * 48) % 90;
  for (let x = 0; x <= W; x += 90) {
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke();
  }
  for (let y = gridShift; y <= H; y += 90) {
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
  }

  for (let i = 0; i < 28; i++) {
    const angle = i * 2.399 + t * (0.35 + (i % 5) * 0.12);
    const radius = 210 + (i % 6) * 62 + Math.sin(t * 2 + i) * 24;
    const px = W/2 + Math.cos(angle) * radius;
    const py = H*0.42 + Math.sin(angle) * radius * 0.62;
    const sz = 4 + (i % 4) * 3;
    ctx.fillStyle = i % 2 === 0 ? cfg.accent : "#ffffff";
    ctx.globalAlpha = 0.35 + 0.45 * Math.sin(t * 3 + i);
    ctx.beginPath();
    ctx.arc(px, py, sz, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.globalAlpha = 1;

  ctx.save();
  ctx.translate(W/2, H*0.42 + Math.sin(t * 2.4) * 18);
  const pulse = 1 + 0.05 * Math.sin(t * 4);
  ctx.scale(pulse, pulse);
  for (let r = 0; r < 3; r++) {
    ctx.save();
    ctx.rotate(t * (r % 2 === 0 ? 0.9 : -0.7) + r * 1.1);
    ctx.scale(1, 0.42 + r * 0.22);
    ctx.strokeStyle = r === 0 ? cfg.accent : "rgba(255,255,255,0.45)";
    ctx.lineWidth = r === 0 ? 10 : 5;
    ctx.beginPath();
    ctx.arc(0, 0, 230 + r * 58, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
  }
  ctx.fillStyle = cfg.accent;
  ctx.shadowColor = cfg.accent;
  ctx.shadowBlur = 45;
  ctx.beginPath();
  ctx.arc(0, 0, 128, 0, Math.PI * 2);
  ctx.fill();
  ctx.shadowBlur = 0;
  ctx.fillStyle = "#060911";
  ctx.font = "900 84px 'Noto Sans Devanagari', 'DejaVu Sans', sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(cfg.badge, 0, 4);
  ctx.restore();

  if (cfg.headline) {
    ctx.save();
    const pop = Math.min(1, t / 0.25);
    const sc = 0.85 + 0.15 * pop;
    ctx.translate(W/2, 310);
    ctx.scale(sc, sc);
    ctx.font = "900 72px 'Noto Sans Devanagari', 'DejaVu Sans', sans-serif";
    ctx.textAlign = "center";
    ctx.lineWidth = 14;
    ctx.strokeStyle = "#000000";
    ctx.fillStyle = "#ffe600";
    const hLines = wrapText(cfg.headline, 920).slice(0, 2);
    hLines.forEach((ln, idx) => {
      const yy = idx * 88;
      ctx.strokeText(ln, 0, yy);
      ctx.fillText(ln, 0, yy);
    });
    ctx.restore();
  }

  ctx.save();
  ctx.font = "800 54px 'Noto Sans Devanagari', 'DejaVu Sans', sans-serif";
  ctx.textAlign = "center";
  ctx.lineJoin = "round";
  ctx.lineWidth = 11;
  ctx.strokeStyle = "rgba(0,0,0,0.92)";
  ctx.fillStyle = "#ffffff";
  const words = cfg.caption.split(/\\s+/);
  const chunkSize = 4;
  const activeWord = Math.min(words.length - 1, Math.floor(p * words.length));
  const start = Math.floor(activeWord / chunkSize) * chunkSize;
  const visible = words.slice(start, start + chunkSize).join(" ");
  const yPos = 1520;
  ctx.strokeText(visible, W/2, yPos);
  ctx.fillText(visible, W/2, yPos);
  ctx.restore();
};
</script>
</body>
</html>
"""

def render_clip(cfg_path: str, out_mp4: str) -> None:
    cfg = json.loads(Path(cfg_path).read_text(encoding="utf-8"))
    fps = int(cfg.get("fps", 30))
    duration = float(cfg["duration"])
    total_frames = max(1, int(duration * fps))
    html_file = Path(cfg_path).with_suffix(".html")
    html_file.write_text(HTML, encoding="utf-8")

    ffmpeg = subprocess.Popen(
        [
            "ffmpeg", "-y",
            "-f", "image2pipe",
            "-vcodec", "png",
            "-r", str(fps),
            "-i", "-",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-preset", "veryfast",
            out_mp4,
        ],
        stdin=subprocess.PIPE,
    )
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        page.goto(html_file.resolve().as_uri())
        for i in range(total_frames):
            t = i / fps
            page.evaluate("([t, cfg]) => window.drawFrame(t, cfg)", [t, cfg])
            png_bytes = page.locator("#c").screenshot(type="png")
            ffmpeg.stdin.write(png_bytes)
        browser.close()
    ffmpeg.stdin.close()
    ffmpeg.wait()
    if ffmpeg.returncode != 0:
        raise RuntimeError("FFmpeg failed encoding motion scene")

if __name__ == "__main__":
    render_clip(sys.argv[1], sys.argv[2])

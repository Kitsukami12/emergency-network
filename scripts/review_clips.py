"""Filter split clips by length and build a review page.
Usage (project root): python scripts/review_clips.py data/clips/split
Opens review.html: hover a card to preview, tick the accidents to keep,
press 'Copy keep command', paste it into the terminal."""
import html
import subprocess
import sys
from pathlib import Path

SRC = Path(sys.argv[1] if len(sys.argv) > 1 else "data/clips/split")
MIN_S, MAX_S = 4.0, 25.0
SHORT = SRC.parent / "split_rejected"
POSTERS = SRC.parent / "posters"
SHORT.mkdir(exist_ok=True)
POSTERS.mkdir(exist_ok=True)


def duration(p):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(p)], capture_output=True, text=True)
    try:
        return float(out.stdout.strip())
    except ValueError:
        return 0.0


cards, rejected = [], 0
for p in sorted(SRC.glob("*.mp4")):
    d = duration(p)
    if d < MIN_S or d > MAX_S:
        p.rename(SHORT / p.name)
        rejected += 1
        continue
    poster = POSTERS / (p.stem + ".jpg")
    if not poster.exists():
        subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(d / 2), "-i", str(p),
                        "-frames:v", "1", "-vf", "scale=320:-1", "-y", str(poster)])
    cards.append((p, poster, d))

items = "\n".join(
    f'<label class="c"><input type="checkbox" value="{html.escape(p.name)}">'
    f'<video src="split/{html.escape(p.name)}" poster="posters/{html.escape(q.name)}" '
    f'preload="none" muted loop onmouseover="this.play()" onmouseout="this.pause()"></video>'
    f'<span>{html.escape(p.stem.split("Scene-")[-1])} &middot; {d:.0f}s</span></label>'
    for p, q, d in cards)

page = f"""<!doctype html><meta charset="utf-8"><title>Review clips</title>
<style>body{{font-family:system-ui;background:#0e1a21;color:#e6f0f3;margin:0}}
header{{position:sticky;top:0;background:#12242d;padding:10px 16px;display:flex;gap:16px;align-items:center}}
main{{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px;padding:14px}}
.c{{position:relative;display:block;border:2px solid transparent;border-radius:8px;overflow:hidden;background:#000}}
.c:has(input:checked){{border-color:#38bdf8}}
video{{width:100%;display:block}}span{{position:absolute;left:6px;bottom:6px;background:#000a;padding:2px 6px;border-radius:4px;font-size:12px}}
input{{position:absolute;top:8px;left:8px;width:20px;height:20px;z-index:2}}
button{{padding:7px 12px;border-radius:6px;border:0;background:#38bdf8;font-weight:600;cursor:pointer}}</style>
<header><b>{len(cards)} clips</b><span id=n>0 selected</span>
<button onclick="copyCmd()">Copy keep command</button></header>
<main>{items}</main>
<script>
const boxes=[...document.querySelectorAll('input')];
boxes.forEach(b=>b.onchange=()=>n.textContent=boxes.filter(x=>x.checked).length+' selected');
function copyCmd(){{
 const f=boxes.filter(x=>x.checked).map(x=>x.value);
 const cmd='mkdir -p data/clips/keep && cd data/clips/split && cp '+f.join(' ')+' ../keep/ && cd -';
 navigator.clipboard.writeText(cmd);alert(f.length+' clips: command copied');}}
</script>"""
out = SRC.parent / "review.html"
out.write_text(page)
print(f"kept {len(cards)} clips, moved {rejected} to {SHORT} (shorter than {MIN_S}s or longer than {MAX_S}s)")
print("open", out)
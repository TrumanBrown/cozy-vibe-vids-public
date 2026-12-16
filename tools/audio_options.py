"""Short A/V clips of one stretch of a render with its sound made several ways, to choose a sound by ear (2026-11-24:
Truman heard the Enchanter's Tower's fire crackle as a bit high and not natural, and asked for options to review). Each
option is a few scene audio settings laid over the render's own (fire_style, extra_db, ...): the picture, the music plan
and the rest of the mix stay as the video has them, so the options differ only in what their settings change.

  .venv\\Scripts\\python tools\\audio_options.py <render dir> --options <options.json> --start <s> [--seconds 40]
         [--music <music_plan.json>] [--out <dir>]

options.json: [{"id": "A", "title": "...", "about": "...", "audio": {"fire_style": "synth"}}, ...]; settings under "music"
(ambience_db, how far the ambience sits under the music) go into a copy of the music plan. For each option it
writes <id>.mp4 (the picture at 1080p with the ambience and music mixed as in the video, tools/audio.py --music) and
<id>_ambience.m4a (the ambience alone, no music), then index.html and index.md with a player for each. The render must
cover the stretch; its timeline.json is the one used, and its music_plan.json unless --music names another (a render
made with --music off has none). Default --out: out/samples/sound/<scene>/<options file name>/.
"""
import argparse
import copy
import html
import json
import pathlib
import subprocess
import sys

from cozy.audio.ambience import merge
from cozy.media import aac, run_ffmpeg
from cozy.paths import PY, ROOT


def clip_name(o):
    return "".join(c if c.isalnum() else "_" for c in str(o["id"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("render", help="the render folder (out/<scene>/render/<tag>) with the picture")
    ap.add_argument("--options", required=True)
    ap.add_argument("--start", type=float, required=True, help="the stretch's start in the video (s)")
    ap.add_argument("--seconds", type=float, default=40.0)
    ap.add_argument("--music", help="a music_plan.json (default: the render's own, if it has one)")
    ap.add_argument("--out")
    a = ap.parse_args()
    src = pathlib.Path(a.render).resolve()
    man = json.loads((src / "render.json").read_text(encoding="utf-8"))
    r0, rl = float(man.get("from", 0)), float(man.get("length", man.get("duration", 0)))
    if not (r0 <= a.start and a.start + a.seconds <= r0 + rl):
        sys.exit(f"{src.name} covers {r0:g}-{r0 + rl:g} s of the video, not {a.start:g}-{a.start + a.seconds:g}")
    plan = pathlib.Path(a.music).resolve() if a.music else src / "music_plan.json"
    plan = plan if plan.exists() else None
    opts = json.loads(pathlib.Path(a.options).read_text(encoding="utf-8"))
    out = pathlib.Path(a.out) if a.out else ROOT / "out" / "samples" / "sound" / man["scene"] / pathlib.Path(a.options).stem
    out.mkdir(parents=True, exist_ok=True)
    tl0 = json.loads((src / "timeline.json").read_text(encoding="utf-8"))
    rows = []
    for o in opts:
        name = clip_name(o)
        d = out / name
        d.mkdir(exist_ok=True)
        tl = copy.deepcopy(tl0)
        tl["audio"] = merge(tl.get("audio") or {}, o.get("audio") or {})
        (d / "timeline.json").write_text(json.dumps(tl), encoding="utf-8")
        # settings of the music mix (audio.music: ambience_db, how far the ambience sits under the music) live in the plan
        oplan, mus = plan, (o.get("audio") or {}).get("music")
        if plan and mus:
            pj = json.loads(plan.read_text(encoding="utf-8"))
            pj["cfg"] = merge(pj.get("cfg") or {}, mus)
            oplan = d / "music_plan.json"
            oplan.write_text(json.dumps(pj), encoding="utf-8")
        wav = d / "ambience.wav"
        cmd = [PY, ROOT / "tools" / "audio.py", d / "timeline.json", "--start", f"{a.start:g}", "--duration", f"{a.seconds:g}",
               "--out", wav] + (["--music", oplan] if oplan else [])
        print(f"{o['id']}: {o['title']}", flush=True)
        subprocess.run([str(c) for c in cmd], check=True)
        mix = d / "ambience_music.wav" if plan else wav
        clip, amb = out / f"{name}.mp4", out / f"{name}_ambience.m4a"
        run_ffmpeg(["-v", "error", "-y", "-ss", f"{a.start - r0:.3f}", "-t", f"{a.seconds:.3f}", "-i", str(src / "master.mp4"),
                    "-i", str(mix), "-map", "0:v:0", "-map", "1:a:0", "-vf", "scale=1920:-2", "-c:v", "h264_nvenc",
                    "-preset", "p5", "-cq", "23", "-pix_fmt", "yuv420p", *aac("320k"), "-shortest", "-movflags", "+faststart",
                    str(clip)], capture=False)
        run_ffmpeg(["-v", "error", "-y", "-i", str(wav), *aac("320k"), str(amb)], capture=False)
        rows.append({**o, "clip": clip.name, "ambience": amb.name})
    when = f"{int(a.start // 60)}:{int(a.start % 60):02d} to {int((a.start + a.seconds) // 60)}:{int((a.start + a.seconds) % 60):02d}"
    head = (f"{len(rows)} versions of the same {a.seconds:g} seconds of {man['scene']} ({when} of the video). Only the sound "
            "these options change is different; the picture" + (", the music" if plan else "") + " and the rest of the sound "
            "are the same in each. Each has the clip as it would be in the video and the ambience alone, without music.")
    md = [f"# Sound options: {man['scene']}", "", head, ""]
    for o in rows:
        md += [f"## {o['id']}. {o['title']}", "", o.get("about", ""), "", f"- clip: `{out / o['clip']}`",
               f"- ambience alone: `{out / o['ambience']}`", ""]
    (out / "index.md").write_text("\n".join(md), encoding="utf-8")
    css = ("body{font:16px/1.5 system-ui,sans-serif;max-width:62rem;margin:2rem auto;padding:0 1rem;color:#222}"
           "video{width:100%;max-width:960px;background:#000}audio{width:100%;max-width:960px}h2{margin-top:2.5rem}")
    body = [f"<h1>Sound options: {html.escape(man['scene'])}</h1>", f"<p>{html.escape(head)}</p>"]
    for o in rows:
        body += [f"<h2>{html.escape(str(o['id']))}. {html.escape(o['title'])}</h2>", f"<p>{html.escape(o.get('about', ''))}</p>",
                 f'<video controls preload="metadata" src="{o["clip"]}"></video>',
                 f'<p>The ambience alone:</p><audio controls preload="none" src="{o["ambience"]}"></audio>']
    (out / "index.html").write_text("<!doctype html>\n<html><head><meta charset=\"utf-8\"><title>Sound options: "
                                    f"{html.escape(man['scene'])}</title><style>{css}</style></head><body>\n"
                                    + "\n".join(body) + "\n</body></html>\n", encoding="utf-8")
    print(f"options: {out / 'index.html'}")


if __name__ == "__main__":
    main()

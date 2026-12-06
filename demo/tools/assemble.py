"""Join the rendered frames (render.py) with the take's audio into the demo video.

The video runs on simulation time, so the conversation recording (wall-clock time) is cut at
its silences and each spoken piece is placed where the simulation was when it began.
usage: assemble.py <scratch dir> <out.mp4>
"""
import json, re, subprocess, sys
import numpy as np

S, OUT = sys.argv[1], sys.argv[2]; REC = f"{S}/rec"
tl = json.load(open(f"{REC}/timeline.json"))
aw, at = np.array(tl["aw"]), np.array(tl["at"])
tau = lambda w: float(np.interp(w, aw, at)) - tl["sim0"]
length = tl["frames"] / tl["fps"]
r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", f"{REC}/conv.mp3", "-af", "silencedetect=noise=-38dB:d=0.7", "-f", "null", "-"], capture_output=True, text=True)
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f"{REC}/conv.mp3"], capture_output=True, text=True).stdout)
starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]; ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
if len(ends) < len(starts): ends.append(dur)
# spoken pieces = the gaps between silences, padded a little
edges = [0.0] + [v for pair in zip(starts, ends) for v in pair] + [dur]
chunks = [(max(0.0, a - 0.12), min(dur, b + 0.12)) for a, b in zip(edges[0::2], edges[1::2]) if b - a > 0.15]
wall0 = tl["speak"] - 0.05                      # the recording starts as the agent's greeting starts
parts, labels = [f"[1:a]asplit={len(chunks)}" + "".join(f"[s{i}]" for i in range(len(chunks)))], []
print("spoken pieces (audio time -> video time):")
for i, (a, b) in enumerate(chunks):
    d = max(0.0, tau(wall0 + a)); print(f"  {a:6.1f}-{b:6.1f} s -> {d:6.1f} s  (shift {d - (wall0 + a - tl['v0']):+.2f} s)")
    parts.append(f"[s{i}]atrim=start={a:.3f}:end={b:.3f},asetpts=PTS-STARTPTS,adelay={round(d * 1000)}:all=1[c{i}]"); labels.append(f"[c{i}]")
for i, t in enumerate(tl["radio"][:2]):
    parts.append(f"[{2 + i}:a]highpass=f=450,lowpass=f=3000,volume=0.9,adelay={round((t + 0.25) * 1000)}:all=1[r{i}]"); labels.append(f"[r{i}]")
parts.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0:duration=longest,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]")
cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(tl["fps"]), "-i", f"{REC}/frames/%05d.jpg", "-i", f"{REC}/conv.mp3",
       "-i", f"{REC}/radio_copy.mp3", "-i", f"{REC}/radio_arrived.mp3", "-filter_complex", ";".join(parts), "-map", "0:v", "-map", "[a]", "-t", f"{length:.2f}",
       "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-ac", "2", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", OUT]
subprocess.run(cmd, check=True)
print("wrote", OUT, f"{length:.1f} s")

#!/usr/bin/env python3
"""Prove that a composition's frames depend only on their time, not on what was drawn before them.

    python3 seek_probe.py <project> --at 0,4.2,11.5 [--out <dir>] [--json] [--timeout 45000]
    python3 seek_probe.py --self-test

It snapshots each --at time in ascending order, seeks once to a time outside the list, then snapshots the same times
in descending order, all in one HyperFrames run, and compares the two stills of each time byte for byte. That is the
check HyperFrames 0.9.52 documents for its own seek protocol (`snapshot --at 4,0,4`; the two stills at 4 s must be
byte-identical), extended to several times and both directions. Stills render on SwiftShader (--no-browser-gpu) so
the GPU cannot be the difference.

A time whose two stills differ is drawn from state the timeline does not own: a canvas or three.js scene stepped per
seek instead of drawn from e.detail.time, an asset that was still loading on the first seek, a gsap `from` that drifts
on seek-back, unseeded randomness. Include 0 to cover the poster frame: an image decoded under
window.__hf.buildReady and drawn only from hf-seek left the first still at 0 s black and the later one correct.

Exit 0 when every time matches, 1 when any differs (each listed with its two stills, kept in --out to open), 2 when
HyperFrames did not produce the stills. Needs Node and the hf.sh wrapper beside this script.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HF = Path(__file__).resolve().parent / 'hf.sh'


def plan(times):
    """Snapshot order: ascending, one reset seek to a time not in the list, then descending."""
    asc = sorted(set(times))
    reset = 0.0 if 0.0 not in asc else (min([t for t in asc if t > 0], default=1.0) / 2)
    return asc + [reset] + asc[::-1], asc


def probe(project, times, out, timeout=45000):
    order, asc = plan(times)
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    cmd = [str(HF), 'snapshot', str(project), '--at', ','.join(f'{t:g}' for t in order), '--no-end',
           '--no-browser-gpu', '-o', str(out), '--timeout', str(timeout), '--json']
    r = subprocess.run(cmd, capture_output=True, text=True)
    try:
        frames = json.loads(r.stdout)['frames']
    except (json.JSONDecodeError, KeyError, TypeError):
        return 2, {'error': f'snapshot gave no frame list (exit {r.returncode}): {(r.stderr or r.stdout).strip()[-400:]}'}
    if len(frames) != len(order) or not all(Path(f['path']).exists() for f in frames):
        return 2, {'error': f'asked for {len(order)} stills, snapshot wrote {len(frames)}'}
    first, second = frames[:len(asc)], frames[len(asc) + 1:][::-1]
    rows = []
    for t, a, b in zip(asc, first, second):
        ha = hashlib.sha256(Path(a['path']).read_bytes()).hexdigest()
        hb = hashlib.sha256(Path(b['path']).read_bytes()).hexdigest()
        rows.append({'time': t, 'same': ha == hb, 'first': a['path'], 'second': b['path']})
    return (0 if all(x['same'] for x in rows) else 1), {'times': rows, 'order': order, 'out': str(out)}


def report(rc, res, as_json):
    if as_json:
        print(json.dumps(dict(res, rc=rc), indent=1))
        return
    if rc == 2:
        print(f'seek probe: ERROR {res["error"]}')
        return
    for x in res['times']:
        if x['same']:
            print(f'  same    t={x["time"]:g}s')
        else:
            print(f'  DIFFERS t={x["time"]:g}s  {x["first"]}  vs  {x["second"]}')
    bad = sum(not x['same'] for x in res['times'])
    n = len(res['times'])
    print(f'seek probe: {"PASS" if rc == 0 else "FAIL"} {n - bad}/{n} times identical after seeking away and back')


FIXTURE = '''<!doctype html>
<html><head><meta charset="UTF-8"><style>html,body{{margin:0;width:640px;height:360px;background:#000}}</style></head>
<body><div id="root" data-composition-id="main" data-start="0" data-duration="2" data-width="640" data-height="360">
<canvas id="c" width="640" height="360"></canvas></div>
<script>
const ctx = document.getElementById("c").getContext("2d");
{body}
window.addEventListener("hf-seek", e => renderAt(e.detail.time));
renderAt(0);
</script></body></html>
'''

DOT = 'ctx.clearRect(0,0,640,360);ctx.fillStyle="#fff";ctx.beginPath();ctx.arc(X,180,40,0,7);ctx.fill();'
CASES = {
    # drawn from time alone: passes
    'pure': ('function renderAt(t){' + DOT.replace('X', '80+240*t') + '}', 0),
    # steps a position on every seek, so a frame depends on how many seeks came before it: fails
    'stateful': ('let x=80;function renderAt(t){x+=60;' + DOT.replace('X', 'x') + '}', 1),
    # an image decoded under buildReady but drawn only from hf-seek: the first still at 0 s is empty, so it fails
    'ready-no-redraw': ('const img=new Image();img.src="dot.png";window.__hf=window.__hf||{};'
                        'window.__hf.buildReady=window.__hf.buildReady||{};window.__hf.buildReady.img=img.decode();'
                        'function renderAt(t){ctx.clearRect(0,0,640,360);if(img.naturalWidth)ctx.drawImage(img,0,0,640,360);}', 1),
    # the same, with the promise drawing the start state once the image is ready: passes
    'ready-redraw': ('const img=new Image();img.src="dot.png";window.__hf=window.__hf||{};'
                     'window.__hf.buildReady=window.__hf.buildReady||{};'
                     'window.__hf.buildReady.img=img.decode().then(()=>renderAt(0));'
                     'function renderAt(t){ctx.clearRect(0,0,640,360);if(img.naturalWidth)ctx.drawImage(img,0,0,640,360);}', 0),
}


def self_test():
    if not HF.exists() or not shutil.which('npx') or not shutil.which('ffmpeg'):
        print('self-test: needs hf.sh beside this script, npx and ffmpeg', file=sys.stderr)
        sys.exit(2)
    results = []
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        for name, (body, want) in CASES.items():
            p = t / name
            p.mkdir()
            (p / 'index.html').write_text(FIXTURE.format(body=body))
            subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=size=640x360',
                            '-frames:v', '1', str(p / 'dot.png')], check=True)
            rc, res = probe(p, [0, 1.0], t / f'{name}-out')
            results.append((name, rc == want, f'exit {rc}, wanted {want}: {res}'))
    failed = [n for n, ok, _ in results if not ok]
    for n, ok, detail in results:
        if not ok:
            print(f'--- {n}\n{detail}')
    print(f'self-test: {len(results) - len(failed)}/{len(results)} passed' + (f'; failed: {", ".join(failed)}' if failed else ''))
    sys.exit(1 if failed else 0)


def main():
    if '--self-test' in sys.argv:
        self_test()
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('project')
    ap.add_argument('--at', required=True, help='comma-separated seconds; include 0 and the hero moment')
    ap.add_argument('--out', help='where the stills go (default <project>/out/seek-probe)')
    ap.add_argument('--timeout', type=int, default=45000, help='ms HyperFrames waits for readiness and each seek')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    times = [float(x) for x in a.at.split(',') if x.strip()]
    out = a.out or str(Path(a.project) / 'out' / 'seek-probe')
    rc, res = probe(a.project, times, out, a.timeout)
    report(rc, res, a.json)
    sys.exit(rc)


if __name__ == '__main__':
    main()

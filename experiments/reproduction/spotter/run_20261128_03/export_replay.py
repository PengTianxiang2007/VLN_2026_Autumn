"""Build synchronized RGB strips, wall-clock videos and measured stage intervals."""
import json
import argparse
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image
import imageio_ffmpeg

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[3] / 'outputs/spotter/run_20261128_03'
OFFICIAL = RUN.parent / 'run_20261128_01/Spotter/recovery_explore/runs_spotter_20261128_03_pair2_cosmos'
NAMES = ['harness_episode_begin','harness_advance','cosmos_request','screen','judge','execute_plan','_raw_step','_guard_frames','_check_success']
CAMERAS = ('primary','secondary','wrist')


def rows(p):
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


def timestamp(line):
    return datetime.strptime('2026-'+line[:14], '%Y-%m-%d %H:%M:%S').replace(
        tzinfo=timezone(timedelta(hours=8))).timestamp()


def media(case, images, start, duration, folder):
    frames = []
    black = folder/'blank.jpg'
    Image.new('RGB',(960,320),'#15272b').save(black)
    for path, row in images:
        if (row['case'] or [])[:3] != case:
            continue
        if set(CAMERAS)-set(row['files']):
            raise ValueError(f'Incomplete RGB observation at {row["ts"]}')
        strip = Image.new('RGB',(960,320))
        for i, cam in enumerate(CAMERAS):
            with Image.open(path.parent/row['files'][cam]) as im:
                im.thumbnail((320,320))
                strip.paste(im,(320*i+(320-im.width)//2,(320-im.height)//2))
        fn = folder/f'obs{len(frames):04d}.jpg'
        strip.save(fn, quality=90)
        frames.append([round(row['ts']-start,5),fn.name,row['step']])
    assert frames and 0 <= frames[0][0] <= frames[-1][0] <= duration
    clips=[[0,black.name],*frames]
    seq=[]
    for i,(t,name,*_) in enumerate(clips):
        nxt=clips[i+1][0] if i+1<len(clips) else duration
        seq.extend([f"file '{name}'",f'duration {nxt-t:.6f}'])
    seq.append(f"file '{clips[-1][1]}'")
    playlist=folder/'frames.ffconcat'
    playlist.write_text('\n'.join(seq)+'\n')
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-y','-f','concat',
                    '-i',str(playlist),'-vf','fps=5','-t',str(duration),'-threads','2',
                    '-c:v','libx264','-pix_fmt','yuv420p','-crf','20','-movflags','+faststart',
                    str(folder/'episode.mp4')],check=True)
    return frames


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--cases',nargs='+',required=True,help='Per-episode attempt directories; base denotes the original run')
    parser.add_argument('--release',required=True)
    options=parser.parse_args()
    dest=RUN/'exports'/options.release
    dest.mkdir(parents=True,exist_ok=False)
    cases=[]
    for i,attempt in enumerate(options.cases):
        source=RUN if attempt=='base' else RUN/attempt
        official=OFFICIAL if attempt=='base' else OFFICIAL.with_name(OFFICIAL.name.replace('_cosmos','_'+attempt+'_cosmos'))
        logs=(official/'lane40013/driver.log').read_text().splitlines()
        records=[row for f in source.glob('timing-*.jsonl') for row in rows(f)]
        images=sorted(((p,r) for p in (source/'rgb').glob('*/frames.jsonl') for r in rows(p)),key=lambda x:x[1]['ts'])
        done={r.get('call_id') for r in records if r['stage'] in ('qwen_http','qwen_http_error')}
        scored=rows(official/'results.jsonl')
        status='scored'
        if scored:
            score=scored[options.cases[:i].count(attempt)]
            assert isinstance(score['treatment_success'],bool)
        else:
            assert any('CLI returned an error object' in line for line in logs)
            status='context_limit' if any('maximum context length' in line for line in logs) else 'technical_error'
            baseline=OFFICIAL.with_name('runs_spotter_20261128_02_control_cosmos')/'results.jsonl'
            score=next(r for r in rows(baseline) if any('═══ '+':'.join(map(str,[r['task'],r['seed'],r['episode']]))+' ═' in l for l in logs))
            score=dict(score,treatment_success=None,interventions=None)
        key=[score[k] for k in ('task','seed','episode')]
        idx=next(k for k,line in enumerate(logs) if '═══ '+':'.join(map(str,key))+' ═' in line)
        start=timestamp(logs[idx])
        stop=timestamp(next(l for l in logs[idx:] if 'treatment (with judge)' in l or 'CLI returned an error object' in l))
        folder=dest/f'e{i+1}'
        folder.mkdir(parents=True,exist_ok=True)
        lanes=[[] for _ in NAMES]
        incomplete=[]
        for r in records:
            s=r['stage']
            b=r.get('http_end',r['end_unix'])
            a=b-r.get('http_s',r['duration_s'])
            if not start <= a < stop+1:
                continue
            if s.startswith('qwen_http'):
                if score['cell'] not in (r.get('output') or '') and score['cell'] not in r.get('cwd',''):
                    continue
                lane='screen' if r['caller']=='screen_window.py' else 'judge'
                if s=='qwen_http_start':
                    if r['call_id'] not in done:
                        incomplete.append([lane,round(a-start,4)])
                    continue
                label=Path(r['output'] or '').stem
                item=[round(a-start,6),round(b-start,6),label]
                src=Path(r['image']) if r.get('image') else None
                if src and not src.is_absolute():src=Path(r['cwd'])/src
                if src and src.is_file():
                    name=f'input_{len(lanes[NAMES.index(lane)])}_{lane}{src.suffix}'
                    shutil.copyfile(src,folder/name)
                    item.append(name)
                if s=='qwen_http_error':
                    item[2]+=' [HTTP error]'
                lanes[NAMES.index(lane)].append(item)
            elif s in NAMES:
                if r.get('case') and r['case'][:3]!=key:
                    continue
                lanes[NAMES.index(s)].append([round(a-start,6),round(b-start,6)])
        for lane in lanes:lane.sort()
        dur=max(stop-start,max(b for lane in lanes for _,b,*_ in lane))
        frames=media(key,images,start,dur,folder)
        cases.append(dict(status=status,key=key,root=folder.name,duration=dur,instruction=score['instruction'],
                          ctrl=score['control_success'],success=score['treatment_success'],iv=score['interventions'],
                          lanes=lanes,frames=frames,incomplete=incomplete))
    (dest/'index.html').write_text((HERE/'replay.html.in').read_text().replace('__CASES__',json.dumps(cases,separators=(',',':'))))
    for c in cases:
        print(c['key'],c['duration'],[len(l) for l in c['lanes']],len(c['frames']),c['incomplete'])


if __name__=='__main__':
    main()

"""Export the five control episodes from driver boundaries and instrumented spans."""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[3] / 'outputs/spotter/run_20261128_02'
OFFICIAL = RUN.parent / 'run_20261128_01/Spotter/recovery_explore/runs_spotter_20261128_02_control_cosmos'
STAGES = ['harness_episode_begin', 'build_scene_and_reset', 'harness_advance',
          'cosmos_request', 'qwen_http', '_raw_step', '_guard_frames', '_check_success']


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def main():
    logs = (OFFICIAL / 'lane40002/driver.log').read_text().splitlines()
    timed = [row for path in RUN.glob('timing-*.jsonl') for row in rows(path)
             if row['stage'] in STAGES]
    cases = []
    for case in rows(OFFICIAL / 'results.jsonl'):
        key = [case[k] for k in ('task', 'seed', 'episode')]
        idx = next(i for i, line in enumerate(logs) if '═══ ' + ':'.join(map(str, key)) + ' ═' in line)
        last = next(line for line in logs[idx:] if 'control only:' in line)
        def stamp(line):
            return datetime.strptime('2026-' + line[:14], '%Y-%m-%d %H:%M:%S').replace(
                tzinfo=timezone(timedelta(hours=8))).timestamp()
        start, end = stamp(logs[idx]), stamp(last)
        lanes = [[] for _ in STAGES]
        for row in timed:
            b = row['end_unix']
            a = b - row['duration_s']
            if 'case' in row and list(row['case'] or [])[:3] != key:
                continue
            if 'case' not in row and not (start <= a <= b < end + 1):
                continue
            assert start <= a <= b < end + 1
            lanes[STAGES.index(row['stage'])].append([round(a-start, 6), round(b-start, 6)])
        for lane in lanes:
            lane.sort()
        assert lanes[0] and lanes[3] and not lanes[4] and case['ctrl_only']
        cases.append(dict(key=key, duration=end-start, lanes=lanes,
                          success=case['control_success'], ctrl=case['ctrl_s'],
                          instruction=case['instruction']))
    data = json.dumps(cases, separators=(',', ':'))
    dest = RUN / 'exports/episode_trace_01/index.html'
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text((HERE / 'episode_trace.html.in').read_text().replace('__CASES__', data))
    print([(c['key'][0], c['duration'], len(c['lanes'][3])) for c in cases])


if __name__ == '__main__':
    main()

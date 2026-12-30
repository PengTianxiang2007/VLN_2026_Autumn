"""Compare native, repeat-deviation and provisional V3-B on matched OpenNav tasks."""
import contextlib
import csv
import io
from pathlib import Path
from statistics import fmean
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prepare import GROUPS, HERE, PRIOR, read, sha
from report import snapshot, table


def compare():
    with contextlib.redirect_stdout(io.StringIO()):
        current = snapshot()
    result = []
    for group, (_, _, count) in GROUPS.items():
        if sha(HERE/group/'native.json') != sha(PRIOR/group/'native.json'):
            raise ValueError(f'{group} 原版成绩来源不一致')
        previous = table(PRIOR/group/'paired.csv')
        ref = {(r['episode'], int(r['seed'])): r for r in previous}
        if len(previous) != count or len(ref) != count:
            raise ValueError(f'{group} 暂定版成绩缺失或重复')
        rows = []
        for r in current:
            if r['组别'] != group:
                continue
            old = ref[r['任务ID'], r['seed']]
            if (int(old['before']), float(old['base_spl'])) != (r['原版成功'], r['原版SPL']):
                raise ValueError(f"{group} {r['任务ID']} 原版成绩不匹配")
            front = {k: r[k] for k in ('截至北京时间','组别','子集','任务ID','seed','状态','原版成功','原版SPL')}
            front.update(新版成功=r.pop('当前成功', ''), 新版SPL=r.pop('当前SPL', ''),
                         暂定版V3B成功=old['success'], 暂定版V3BSPL=old['spl'])
            rows.append({**front, **r})
        result.extend(rows)
        scored = [r for r in rows if r['状态'] == '已评分']
        n = len(scored)
        interruptions = len(read(HERE/group/'summary.json')['technical_interruptions'])
        print(group, f'已评分 {n}/{count}，进行中 {len(rows)-n}，技术中断 {interruptions}')
        if n:
            for v in ('原版', '新版', '暂定版V3B'):
                wins = sum(int(r[v+'成功']) for r in scored)
                spl = fmean(float(r[v+'SPL']) for r in scored)
                print(f'  {v} {wins}/{n} ({wins/n:.1%}) SPL {spl:.4f}')
    return result


if __name__ == '__main__':
    rows = compare()
    if rows:
        print(rows[0]['截至北京时间'])
        if len(sys.argv) > 1:
            with Path(sys.argv[1]).open('w', encoding='utf-8-sig', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
                writer.writeheader()
                writer.writerows(rows)

"""Export the 14 valid Qwen short-output episodes on the existing RxR replay."""
import hashlib
import json
import os
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
RUN = ROOT / 'outputs' / HERE.parents[1].relative_to(ROOT / 'experiments')
DEST = RUN / 'exports' / HERE.name
BASE = ROOT / 'outputs/crossing_analysis/rxr_seed2_400/run_20261123_01/exports/sampler_v002_active_20261127_01'
ARCHIVE = 'qwen27b_rxr_valid14_offline.zip'


def read(path):
    return json.loads(path.read_bytes())


def section(page, start, end, replacement):
    left, right = page.index(start), page.index(end, page.index(start))
    return page[:left] + replacement + page[right:]


def main():
    results = read(RUN / 'results.json')
    summary = read(RUN / 'summary.json')
    translations = read(HERE / 'progress_en.json')
    media = json.loads((BASE / 'cases.js').read_text().split('=',1)[1].strip().removesuffix(';'))
    cases = []
    for original in media:
        eid = original['id']
        row = results[eid]
        if not row['valid']:
            continue
        folder = Path(row['source'])
        path = next((folder / 'run/cases').glob('*/result.json'))
        data = read(path)
        dd = read(folder / 'dedup/cases' / path.parent.name / 'result.json')
        case = {key:original[key] for key in ('id','pose','instruction','floor','ref','goal')}
        assert data['episode_id'] == eid and all(case['instruction']) and len(case['instruction']) == 2
        turns = []
        nodes = []
        for t in data['reviews']:
            assert t['status'] == 'ok'
            a = t['answer']
            zh = a['semantic_progress']
            progress = [zh, translations[hashlib.sha256(zh.encode()).hexdigest()[:16]]] if zh is not None else None
            nodes.append(dict(id=t['node_id'],frame=t['node_frame']))
            turns.append(dict(id=t['node_id'], previous_frame=t['from_frame'], current_frame=t['to_frame'],
                anchor=t['progress_anchor'], seconds=t['elapsed_seconds'], initial=t['mode']=='initialization',
                images=[im['frame'] for im in t['images']], answer=dict(verdict=a['verdict'],semantic_progress=progress)))
        target = row['rollback_target']
        last = turns[-1]
        assert [(n['id'],n['frame']) for n in nodes] == [(n['id'],n['frame']) for n in row['retained'][:len(nodes)]]
        assert bool(target) == (last['answer']['verdict'] == 'deviated')
        if target:
            assert row['alarm_interval'] == [last['previous_frame'],last['current_frame']]
            assert target['frame'] == last['previous_frame'] and row['alarm_available_frame'] == data['reviews'][-1]['available_at_frame']
        case['number'] = path.parent.name
        case['review'] = dict(target=target['node_id'] if target else None,to=last['current_frame'],
            ready=row['alarm_available_frame'],nodes=nodes, retained=len(row['retained']), turns=turns,
            seconds=row['case_seconds'], decisions=[dict(a=d['previous_frame'],b=d['current_frame'],relation=d['relation']) for d in dd['decisions']])
        case['review']['from'] = last['previous_frame']
        cases.append(case)
    cases.sort(key=lambda c:not c['review']['target'])
    alarm_count = sum(bool(c['review']['target']) for c in cases)
    assert (len(cases),alarm_count,len(results)) == (summary['valid'],len(summary['alarm_ids']),summary['completed']) == (14,8,30)
    turn_count=sum(len(c['review']['turns']) for c in cases)
    page=(ROOT/'core/rxr_review_c11.html').read_text()
    header='<header><button id="language">English</button><h1 data-zh="Qwen27B · RxR 偏航评审回放" data-en="Qwen27B · RxR deviation review"></h1><span data-zh="Qwen精简版1 · 三选一去重 · 30 条中通过校验的 14 条" data-en="Qwen compact v1 · three-way deduplication · 14 valid episodes out of 30"></span></header>'
    metrics=[(len(cases),'有效轨迹','Valid episodes'),(alarm_count,'首次偏航报警','First deviation alarms'),
             (len(cases)-alarm_count,'未报警','No alarm'),(turn_count,'节点评审（含初始化）','Reviews including initialization')]
    stats=''.join(f'<div class="metric"><strong>{n}</strong><span data-zh="{zh}" data-en="{en}"></span></div>' for n,zh,en in metrics)
    page=section(page,'<header>','<main class="layout">',header+'<section class="stats">'+stats+'</section>')
    page=section(page,'const reviewLabel=', 'function rgb()', (HERE/'review.js').read_text()+'\n')
    page=section(page,'<label class="layer"><input type="checkbox" id="showCandidates"','<label class="layer"><input type="checkbox" id="kept"', '')
    page=page.replace(",'showCandidates'",'')
    page=page.replace("b.textContent='Ep '+c.id", "b.textContent=c.number+' · Ep '+c.id")
    page=page.replace('<div id="reviewText"></div>', '<div id="reviewText"></div><h3 data-zh="本轮模型实际看到的帧" data-en="Frames shown to the model"></h3><div class="controls" id="evidenceFrames"></div>')
    details='<p id="caseTiming"></p><p id="nodeNote"></p><details><summary data-zh="逐个候选的去重结果" data-en="Candidate deduplication decisions"></summary><div id="dedupList"></div></details>'
    page=page.replace('<select id="picker"></select>', '<select id="picker"></select>'+details)
    page=page.replace('R 为模型指定的回退目标。本轮仅做偏航判断。','R 表示报警时指定的回退目标。轨迹来自原始录像，本轮离线评审未执行物理回退。').replace('R marks the assigned rollback target. This run evaluated deviation only.','R marks the assigned rollback target. The path is the original recording. No physical rollback was executed in this offline review.')
    page=page.replace('筛选后保留节点','已评审有效节点').replace('Retained checkpoints','Reviewed checkpoints')
    download=f'<p><a id="download" href="{ARCHIVE}" download hidden data-zh="下载全部 14 条离线回放" data-en="Download all 14 episodes for offline replay"></a></p>'
    page=page.replace('<div id="cases"></div>','<div id="cases"></div>'+download)
    page=page.replace('select(CASES[0]);',"byId('download').hidden = location.protocol === 'file:';\nselect(CASES[0]);")
    DEST.mkdir(parents=True,exist_ok=False)
    (DEST/'index.html').write_text(page)
    # The data script uses local paths and works when opened directly from the offline ZIP.
    (DEST/'cases.js').write_text('const CASES = '+json.dumps(cases,ensure_ascii=False,separators=(',',':'))+';\n')
    assets=['cases.js']
    for c in cases:
        folder=Path('assets')/c['id']
        (DEST/folder).mkdir(parents=True)
        for name in ['floor.png',*[f'{i}.jpg' for i in range((len(c['pose'])+8)//9)]]:
            path=folder/name
            os.link(BASE/path,DEST/path)
            assets.append(str(path))
    with ZipFile(DEST/ARCHIVE,'x') as zip_file:
        for path in ['index.html',*assets]:
            zip_file.write(DEST/path,path)
    (DEST/'online_manifest.json').write_text(json.dumps(dict(html='index.html',assets=[*assets,ARCHIVE]),indent=2)+'\n')
    print(json.dumps(dict(cases=len(cases),alarms=alarm_count,reviews=turn_count,frames=sum(len(c['pose']) for c in cases),
        archive_bytes=(DEST/ARCHIVE).stat().st_size,public_files=len(assets)+2)))


if __name__ == '__main__':
    main()

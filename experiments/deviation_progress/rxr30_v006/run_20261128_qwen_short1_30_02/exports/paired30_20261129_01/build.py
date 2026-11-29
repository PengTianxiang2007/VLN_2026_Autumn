"""Export the paired RxR30 offline Qwen reviews on the valid14 replay template."""
from pathlib import Path
import hashlib
import json
import os
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
SERIES = ROOT / 'outputs/deviation_progress/rxr30_v006'
CROSS = SERIES / HERE.parents[1].name
UNIFORM = SERIES / 'run_20261128_qwen_uniform30_01'
PREVIOUS = SERIES / 'run_20261128_qwen_short1_30_01/exports/valid14_20261128_01'
MEDIA = ROOT / 'outputs/crossing_analysis/rxr_seed2_400/run_20261123_01/exports/sampler_v002_active_20261127_01'
DEST = CROSS / 'exports' / HERE.name
ARCHIVE = 'qwen27b_rxr_paired30_offline.zip'


def read(path):
    return json.loads(path.read_bytes())


def review(folder, row, retained, target, ready, interval, seconds, translations):
    source, = (folder / 'run/cases').glob('*/result.json')
    record = read(source)
    turns = []
    for raw in record['reviews']:
        assert raw['status'] == 'ok'
        answer = raw['answer']
        zh = answer['semantic_progress']
        progress = None if zh is None else [zh, translations[hashlib.sha256(zh.encode()).hexdigest()[:16]]]
        turns.append(dict(id=raw['node_id'], previous_frame=raw['from_frame'], current_frame=raw['to_frame'],
                          anchor=raw['progress_anchor'], seconds=raw['elapsed_seconds'], initial=raw['mode']=='initialization',
                          images=[im['frame'] for im in raw['images']],
                          answer=dict(verdict=answer['verdict'], semantic_progress=progress)))
    nodes = [dict(id=t['id'], frame=t['current_frame']) for t in turns]
    assert record['episode_id'] == folder.name and row['valid'] and len(turns) == row['reviewed']
    assert [n['frame'] for n in nodes] == retained[:len(nodes)]
    last = turns[-1]
    assert (target is not None) == (last['answer']['verdict']=='deviated')
    if target:
        assert interval == [last['previous_frame'],last['current_frame']] and ready == record['reviews'][-1]['available_at_frame']
        assert target['frame'] == last['previous_frame']
    result = dict(target=target['node_id'] if target else None, to=last['current_frame'], ready=ready, nodes=nodes,
                  turns=turns, retained=len(retained), seconds=seconds, decisions=[])
    result['from'] = last['previous_frame']
    return source.parent.name, result


def make_cases():
    cross, uniform = read(CROSS/'results.json'), read(UNIFORM/'results.json')
    frames = read(UNIFORM/'plan.json')['frames']
    old_translation = ROOT/'experiments'/PREVIOUS.relative_to(ROOT/'outputs')/'progress_en.json'
    translations = {**read(old_translation), **read(HERE/'progress_en.json')}
    originals = json.loads((MEDIA/'cases.js').read_text().split('=',1)[1].strip().removesuffix(';'))
    cases = []
    assert len(cross)==30 and set(cross)==set(uniform)=={o['id'] for o in originals}
    for original in originals:
        case = {key:original[key] for key in ('id','pose','floor','goal','ref','instruction','decision','confirm')}
        eid = case['id']
        c, u = cross[eid], uniform[eid]
        folder = CROSS / ('attempt_'+str(c['attempts'])) / eid
        assert folder == Path(c['source']) or folder.name == Path(c['source']).name and folder.parent.name == Path(c['source']).parent.name
        number, first = review(folder,c,[n['frame'] for n in c['retained']],c['rollback_target'],
                               c['alarm_available_frame'],c['alarm_interval'],c['case_seconds'],translations)
        decisions = read(folder/'dedup/cases'/number/'result.json')['decisions']
        first['decisions'] = [dict(a=d['previous_frame'], b=d['current_frame'], relation=d['relation']) for d in decisions]
        other, second = review(UNIFORM/('attempt_'+str(u['attempt']))/eid,u,frames[eid],u['target'],u['alarm'],
                               u['interval'],u['seconds'],translations)
        assert number == other and u['baseline_alarm']==first['ready'] and len(frames[eid])==len(c['retained'])
        assert case['decision']==u['decision'] and case['confirm']==u['confirm'] and all(case['instruction'])
        case.update(number=number, methods=[first,second])
        cases.append(case)
    return sorted(cases,key=lambda c:c['number'])


def make_page(cases):
    page = (PREVIOUS/'index.html').read_text()
    counts = [sum(c['methods'][i]['ready'] is not None for c in cases) for i in (0,1)]
    metrics = [(len(cases),'配对轨迹','Paired episodes'),(counts[0],'Crossing 报警','Crossing alarms'),
               (counts[1],'均匀采样报警','Uniform alarms'),
               (sum(len(r['turns']) for c in cases for r in c['methods']),'两组评审总次数','Reviews across both methods')]
    stats = ''.join(f'<div class="metric"><strong>{n}</strong><span data-zh="{zh}" data-en="{en}"></span></div>' for n,zh,en in metrics)
    left, right = page.index('<section class="stats">'),page.index('<main class="layout">')
    page = page[:left]+'<section class="stats">'+stats+'</section>'+page[right:]
    page = page.replace('Qwen精简版1 · 三选一去重 · 30 条中通过校验的 14 条','同一批 30 条原版错选轨迹 · Crossing 与等节点数均匀采样')
    page = page.replace('Qwen compact v1 · three-way deduplication · 14 valid episodes out of 30','30 original wrong-route trajectories · Crossing and matched-count uniform sampling')
    page = page.replace('qwen27b_rxr_valid14_offline.zip',ARCHIVE).replace('全部 14 条','全部 30 条').replace('all 14 episodes','all 30 episodes')
    page = page.replace('<fieldset class="filterBox">','''<div class="controls"><label for="method" data-zh="评审方案" data-en="Review method"></label><select id="method"><option value="0" data-zh="Crossing 节点" data-en="Crossing checkpoints"></option><option value="1" data-zh="等节点数均匀采样" data-en="Matched-count uniform sampling"></option></select></div><p id="pairedAlarms"></p><div class="controls" id="annotations"></div><fieldset class="filterBox">''',1)
    page = page.replace("const reviewLabel =", "let method=0;\nfor(const c of CASES) c.review=c.methods[method];\nconst reviewLabel =")
    # The original template is used unchanged for map/RGB playback, review turns and evidence jumps.
    page = page.replace('const progress=answer.semantic_progress;', '''const describe=r=>r.ready===null?L("未报警","No alarm"):"F"+r.ready;
  set("pairedAlarms",L("首次报警可用帧","First available alarm frame")+" · Crossing "+describe(item.methods[0])+" / "+L("均匀","Uniform")+" "+describe(item.methods[1]));
  byId("annotations").replaceChildren(frameButton(L("人工标注 · 错选","Annotated wrong choice"),item.decision),frameButton(L("人工标注 · 确认","Annotated confirmation"),item.confirm));
  byId("dedupList").closest("details").hidden=method===1;
  const progress=answer.semantic_progress;''')
    page = page.replace('L("去重后有效节点","retained checkpoints")','(method===0?L("去重后有效节点","retained checkpoints"):L("全程均匀采样点","uniform samples on full path"))')
    page = page.replace('select(CASES[0]);','''byId("method").onchange=e=>{
  stop();
  method=Number(e.target.value);
  for(const c of CASES) c.review=c.methods[method];
  const next=item.review.turns.findIndex(t=>t.current_frame>=step);
  reviewIndex=next<0?item.review.turns.length-1:next;
  updateLanguage();
};
select(CASES[0]);''')
    return page


def main():
    cases = make_cases()
    page = make_page(cases)
    DEST.mkdir(parents=True,exist_ok=False)
    (DEST/'index.html').write_text(page)
    (DEST/'cases.js').write_text('const CASES = '+json.dumps(cases,ensure_ascii=False,separators=(',',':'))+';\n')
    assets = ['cases.js']
    for case in cases:
        folder=Path('assets')/case['id']
        (DEST/folder).mkdir(parents=True)
        for name in ['floor.png',*[f'{i}.jpg' for i in range((len(case['pose'])+8)//9)]]:
            path=folder/name
            os.link(MEDIA/path,DEST/path)
            assets.append(str(path))
    with ZipFile(DEST/ARCHIVE,'x') as archive:
        for path in ['index.html',*assets]:
            archive.write(DEST/path,path)
    (DEST/'online_manifest.json').write_text(json.dumps(dict(html='index.html',assets=[*assets,ARCHIVE]),indent=2)+'\n')
    print('Cases:',len(cases),'Frames:',sum(len(c['pose']) for c in cases),'Reviews:',[sum(len(c['methods'][i]['turns']) for c in cases) for i in (0,1)],'Files:',len(assets)+2)


if __name__=='__main__':
    main()

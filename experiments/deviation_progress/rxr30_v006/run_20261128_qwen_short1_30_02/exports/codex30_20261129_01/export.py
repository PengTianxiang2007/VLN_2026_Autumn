"""Add frozen RxR full-method Codex reviews to the bilingual Qwen replay."""
from pathlib import Path
import json
import os
import shutil
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'paired30_20261129_01'))
import build as paired
import online as previous_online

ROOT = paired.ROOT
DEST = paired.DEST.parent/HERE.name
ARCHIVE = 'rxr_qwen_codex30_offline.zip'
FULL = ROOT/'outputs/recovery_ablation/rxr30/run_20261127_01'
EARLIER = paired.SERIES/'run_20261127_04_astra62_10'
read = paired.read


def codex_review(case, manifest):
    eid = case['id']
    folder = EARLIER/eid if eid in manifest['reused'] else FULL/'cases'/eid/'full/detection'
    result = read(folder/'review/result.json')
    outcome = read(folder/'outcome.json')
    assert str(result['episode_id'])==eid==str(outcome['episode_id']) and int(result['case_number'])==int(case['number'][1:])
    session = read(folder/'review/codex/session.json')['config']
    assert (session['model'],session['reasoning_effort'])==(manifest['model'],manifest['effort'])
    calls = {}
    for path in (folder/'review/codex/turns').glob('*/response.json'):
        call = read(path)
        assert call['turn'] not in calls
        calls[call['turn']] = call['elapsed_seconds']
    turns = []
    for raw in result['deviation_reviews']:
        answer = raw['answer']
        assert answer['current_id']==raw['current_id'] and raw['instruction_en']==case['instruction'][1]
        images = sorted(map(int,raw['available_images']))
        attached = raw['attached_frames']
        assert set(attached)<=set(images) and all(0<=f<len(case['pose']) for f in images)
        turns.append(dict(id=raw['current_id'].split(':')[1], previous_frame=raw['previous_frame'],
                          current_frame=raw['current_frame'], initial=raw['mode']=='initialization',
                          answer=answer, seconds=calls[raw['turn']], images=images, attached=attached))
    target = outcome['rollback_target']
    last = turns[-1]
    assert outcome['interval']==[last['previous_frame'],last['current_frame']]
    assert bool(target)==(last['answer']['verdict']=='deviated')
    assert not target or target==result['deviation_reviews'][-1]['previous_id']
    review = dict(target=target, ready=outcome['alarm_available_frame'], to=last['current_frame'],
                  nodes=[dict(id=n['id'],frame=n['index']) for n in result['review_nodes']],
                  turns=turns, seconds=sum(calls.values()),
                  decisions=[dict(a=d['previous_frame'],b=d['current_frame'],action=d['action']) for d in result['decisions']])
    review['from']=last['previous_frame']
    return review


def replay_page(cases):
    page=(paired.DEST/'index.html').read_text()
    def replace(old,new):
        nonlocal page
        assert old in page, old
        page=page.replace(old,new)
    def stat(label,en,n):
        return f'<div class="metric"><strong>{n}</strong><span data-zh="{label}" data-en="{en}"></span></div>'
    alarms=sum(c['methods'][2]['ready'] is not None for c in cases)
    replace(stat('两组评审总次数','Reviews across both methods',521),stat('Codex 报警','Codex alarms',alarms))
    replace('Qwen27B · RxR','Qwen27B / Codex · RxR')
    replace('Crossing 与等节点数均匀采样','Qwen27B 两种采样方案与 Codex 完整方法')
    replace('Crossing and matched-count uniform sampling','two Qwen27B sampling methods and the full Codex method')
    replace('data-zh="Crossing 节点" data-en="Crossing checkpoints"','data-zh="Qwen27B · Crossing 节点" data-en="Qwen27B · Crossing checkpoints"')
    replace('data-zh="等节点数均匀采样" data-en="Matched-count uniform sampling"></option></select>',
            'data-zh="Qwen27B · 等节点数均匀采样" data-en="Qwen27B · Matched-count uniform"></option>'
            '<option value="2" data-zh="Codex · 偏航识别（Astra medium）" data-en="Codex · Deviation review (Astra medium)"></option></select>')
    replace('function reviewPanel()', (HERE/'codex-panel.js').read_text()+'\nfunction reviewPanel()')
    replace('+describe(item.methods[1]));','+describe(item.methods[1])+" / Codex "+describe(item.methods[2]));')
    replace('const progress=answer.semantic_progress;', 'if(method===2){codexPanel(r,turn); return;}\n  const progress=answer.semantic_progress;')
    replace('逐个候选的去重结果','逐个候选的筛选与去重结果')
    replace('Candidate deduplication decisions','Candidate screening and deduplication')
    replace(paired.ARCHIVE,ARCHIVE)
    return page


def main():
    manifest=read(FULL/'manifest.json')
    cases=json.loads((paired.DEST/'cases.js').read_text().split('=',1)[1].strip().removesuffix(';'))
    assert {c['id'] for c in cases}==set(manifest['episodes']) and len(cases)==30
    for case in cases:
        case['methods'].append(codex_review(case,manifest))
    page=replay_page(cases)
    DEST.mkdir(parents=True,exist_ok=False)
    (DEST/'index.html').write_text(page)
    (DEST/'cases.js').write_text('const CASES = '+json.dumps(cases,ensure_ascii=False,separators=(',',':'))+';\n')
    shutil.copytree(paired.DEST/'assets',DEST/'assets',copy_function=os.link)
    with ZipFile(paired.DEST/paired.ARCHIVE) as source,ZipFile(DEST/ARCHIVE,'x') as archive:
        for name in source.namelist():
            archive.write(DEST/name,name)
    previous_online.DEST=DEST
    previous_online.ONLINE=DEST/'online'
    previous_online.ARCHIVE=ARCHIVE
    previous_online.main()
    print('Episodes',len(cases),'Codex reviews',sum(len(c['methods'][2]['turns']) for c in cases))


if __name__=='__main__':
    main()

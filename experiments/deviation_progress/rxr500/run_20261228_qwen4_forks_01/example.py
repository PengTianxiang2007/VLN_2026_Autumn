"""Export only the stored row, its source frames and the corresponding later request entries."""
import json
from pathlib import Path
from review import HERE, OUT, OLD, ROOT, load

def collect(phase, arm, tag, at):
    inspected = load(HERE/phase/f'{arm}_readback.json')
    evidence = next(r for r in inspected if r['tag']==tag and r['fork']['at']==at)
    assert evidence['assessment']=='ok' and evidence['reads']
    src = OUT/phase/arm/tag
    file = src/'result.json'
    index = evidence['row_index']
    row = load(file)['memory']['spatiotemporal'][index]
    assert evidence['fork'] in row['forks']
    history=[]
    for read in evidence['reads']:
        req=load(src/read['file'])['input']
        fork=req['data']['prior']['latest_fork']
        assert fork==evidence['fork']
        history.append(dict(file=read['file'],window=[req['data']['start'],req['data']['end']],
                            latest_fork=fork))
    return dict(variant=arm,folder=str(src.relative_to(ROOT)),memory_file=file.name,
                path=f'memory.spatiotemporal[{index}].forks',stored_row=row,
                request_path='input.data.prior.latest_fork',read_back=history)

if __name__=='__main__':
    tag='open_asena-1139'
    source=next(c['capture'] for c in load(OLD/'inputs.json') if c['group']+'_'+c['key']==tag)
    data=dict(trajectory=tag,frame_directory=source,frames=['0014.png','0020.png'],
              runs=[collect('dev6',arm,tag,14) for arm in ['T','AA']])
    (HERE/'example.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')

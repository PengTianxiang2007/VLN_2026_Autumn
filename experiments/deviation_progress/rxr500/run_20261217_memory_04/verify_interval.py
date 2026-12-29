"""Compare ordered execution with independent dev answers, without reading outcome labels."""
import io,json,sys
from collections import Counter
from cohort_night import structured,OUT,panel
from reuse import previous
from interval_replay import apply,runtime
import segment_read,legacy_prompts


def verify(phases):
    counts=Counter()
    assert runtime.STAGE==legacy_prompts.STAGE
    assert runtime.SEGMENT==segment_read.SEGMENT and runtime.FIXED_SPACING
    for phase in phases:
        assert phase in ('dev','screen','larger','confirm')
        for g,k,c in panel(phase):
            def earlier(parent):
                return previous(parent, phase if parent==runtime.BASE else 'confirm', g, k)
            m=structured.new_memory(c['instruction'])
            log=io.StringIO()
            rows=list(apply('confirm',None,g,k,c,log,m,earlier,runtime.BASE))
            replies=[json.loads(q) for q in log.getvalue().splitlines()]
            original=json.loads((OUT/(runtime.BASE+'_'+phase)/(g+'_'+k)/'result.json').read_text())['memory']
            assert len(replies)==len(rows)==len(original['temporal'])
            assert m['spatial']==original['spatial']
            assert m['progress']['proof']==original['progress']['proof']
            counts['records']+=1
            for j,(row,reply,orig) in enumerate(zip(rows,replies,original['temporal'])):
                counts['events']+=1
                if not row['stop'] or not j:
                    assert row==orig
                    if j:
                        assert row['views'][0]==row['start']
                        assert ('completed' in reply['data'])==(runtime.BASE=='M181')
                    continue
                parts=reply['parts']
                assert len(parts)==row['requests']
                endpoint=m['progress']['arrival']
                if runtime.VERSION in runtime.WITH_CONFLICT_CHECK and rows[j-1]['verdict']=='off':
                    assert len(parts)==1 and endpoint['whole']==parts[0]['answer']
                    expected=parts[0]['answer']=='No'
                    counts['whole']+=1
                else:
                    stage=parts[0]['answer']
                    assert endpoint['stage']==stage
                    counts[stage]+=1
                    assert (len(parts)==2)==(stage=='A')
                    expected=(stage in ('C','D') or (stage=='A' and
                            parts[-1]['answer']['assessment'] in ('substantial','incompatible')))
                assert row['alarm']==expected
            text=''.join(r['executed'] for r in rows)+m.get('unreviewed',{}).get('executed','')
            assert text==''.join('SFLR'[i] for i in c['actions'] if i)
    print(runtime.VERSION,counts)

if __name__=='__main__':verify(sys.argv[1:])

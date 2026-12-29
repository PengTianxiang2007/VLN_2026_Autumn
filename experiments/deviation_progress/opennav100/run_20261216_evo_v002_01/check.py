"""CPU protocol test on the two real pilot streams. Synthetic replies, no scoring."""
import json
from pathlib import Path
import tempfile
from unittest.mock import patch
import replay
from core.evo_recovery.grounded import GroundedClient, admissible, arbitrate

def simulate(client, job, payload, ids, trace):
    prompt,schema=client.protocol(job,ids,payload)
    assert prompt and schema
    if job=="split":
        return dict(parts=[dict(span=payload["instruction"],relation="route",check="destination")])
    assert ids==sorted(set(ids)) and max(ids)==trace.frame and len(ids)<=8
    assert set(range(max(0,payload["first"]-1),trace.frame+1)) <= set(ids)
    assert "pending" not in payload and "key" not in payload and "success" not in payload
    if job=="verify":
        assert set(payload)=={"original","first","current","proposed_stop","actions","clauses"}
    end=trace.frame
    stop=payload["proposed_stop"]
    answer=dict(before=ids[0] if len(ids)==1 else ids[-2], after=end, grounded=True,
                motion="advanced",clause=0,fact="Two views.",
                issue="premature_stop" if stop else "wrong_exit",
                goal="contradicted" if stop else "unknown",
                verdict="uncertain" if job=="verify" and not stop else "conflict")
    if job=="monitor":
        answer.update(progress="keep",junction=ids[-1],landmark="test")
    assert set(answer)==set(schema["required"])
    trace.event("inference",job=job,frames=ids,elapsed=0,model="stub",response=json.dumps(answer))
    return answer


def check():
    class Trace:
        rows=[{"executed":x} for x in [None,"right","right","forward","forward","forward"]]
        def similarity(self,a,b):
            return 0.4
    t=Trace()
    ids=list(range(6))
    x=dict(before=1,after=5,grounded=True,verdict="conflict",motion="advanced",clause=1,
           issue="wrong_exit",goal="unknown")
    def gate(**kw):
        return admissible(dict(x,**kw),t,ids,0,5,"window")
    assert gate()=="candidate" and gate(after=2)=="no_new_forward"
    assert gate(before=5)=="single_view" and gate(grounded=False)=="no_visual_reference"
    assert gate(issue="premature_stop",goal="contradicted")=="no_endpoint_contradiction"
    assert gate(issue="blocked",motion="stationary")=="unproven_stall"
    t.similarity=lambda a,b: 1
    assert gate()=="no_translation_evidence" and gate(issue="blocked",motion="stationary")=="candidate"
    assert arbitrate(x,x)[0]=="conflict"
    assert arbitrate(x,dict(x,clause=0))[0] is None
    assert arbitrate(x,dict(x,verdict="uncertain"))[0]=="uncertain"
    cases=json.loads((replay.OUT/"cases.json").read_bytes())
    with patch.object(GroundedClient,"__call__",simulate):
        for case,n in zip(cases[:2],[7,8]):
            with tempfile.TemporaryDirectory() as folder:
                result=replay.replay(case,"http://127.0.0.1:1",Path(folder),5)
                assert result["stop"] and len(result["reviews"])==len(result["history"])==n
                assert result["raw_strict"]==result["reviews"][0]["observed_at"]
                assert result["strict"]==result["frames"]-1
                assert result["raw_broad"]<=result["broad"]<result["strict"]
                assert result["reviews"][0]["gate"]=="no_new_forward"
                print(case["key"],result["frames"],n,"OK")
    print("CPU protocol passed; no model loaded.")

if __name__=="__main__":
    check()

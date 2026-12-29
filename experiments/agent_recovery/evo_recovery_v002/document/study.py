"""The controlled studies, followed by the separately evaluated deployment policies."""
from layout import *
from starting import old_runs
from policies import action_example,design,value
from learning import coverage,explore,selectivity
from replication import turning,stopping
from closure import timing
from online import natural,alarms
from evidence import case,literature,neighbors,history
from mechanism import direction,language
from handoff import one_view,interactions,first_action,stop,suffix
from input_rule import semantics,input_rule,reconsider
from fixed_block import initial as matched_blocks
from angle_test import angle_test
from bounds import split as split_bound
from adapt import opportunity as update_bound


def assemble():
    pages=[case,old_runs,literature,neighbors,history,direction,language,one_view,interactions,
           first_action,stop,suffix,natural,alarms,timing,action_example,design,value,coverage,explore,
           turning,stopping,selectivity,semantics,input_rule,reconsider,matched_blocks,angle_test,split_bound,
           update_bound]
    d=Doc('EvoRecoveryNav | 回到路线之后，专家怎样接续')
    for fn in pages:
        fn(d)
    target=WORK/'EvoRecoveryNav.pdf'
    d.save(target)
    assert not d.notes and not d.missing
    with fitz.open(target) as pdf:
        assert len(pdf)==len(pages)==len(pdf.get_toc())
        print('links',sum(len(q.get_links()) for q in pdf))
        for q in pdf:
            assert len(q.get_text())>250
    return target


if __name__=='__main__':
    assemble()

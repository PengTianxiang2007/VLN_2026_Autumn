from unittest import TestCase,main
from recipient import STATES,ARMS,ANGLE,suffix,dev,engine
from measure_transfer import verify_frames,summarize,compare_pose,LABELS


class Recipient(TestCase):
    def test_angles(self):
        for e in ('30','37','179'):
            sign=dev.side(e,'x')
            record=dict(eid=e,scene='x',side=sign)
            for st in STATES:
                moves=suffix(record,st)
                self.assertEqual(len(moves),6)
                self.assertEqual(15*sum(1 if k==sign else -1 for k in moves),ANGLE[st])

    def test_repeated_views(self):
        a=[0,2,4,6,8,10,12,14]
        b=[0,2,4,6,9,12,15,16]
        q=dict(episode_id='01',state='side',frames=a[:-1]+[20],inputs=[
            dict(slots=v,sources=engine.sources(v,14,'repeat')) for v in (a,b)])
        v=verify_frames(q,14,'repeat')
        self.assertEqual(v[0]['images'],' '.join(['20']*8))
        self.assertEqual(v[1]['images'],' '.join(['20']*6+['21','22']))
        q['inputs'][0]['sources'][1]=2
        with self.assertRaises(AssertionError):verify_frames(q,14,'repeat')

    def test_pose(self):
        a=dict(correction='F',handback=1,prefix=[[0,0,0],[1,0,0]],point=dict(xyzw=[0,0,0,1]))
        b=dict(correction='F',handback=1,xyz=a['prefix'],point=dict(xyzw=[0,0,0,-1]))
        self.assertEqual(compare_pose(a,b,1),(0.,0.))

    def test_cluster_unit(self):
        rows=[dict(eid='11',scene='a'),dict(eid='12',scene='a')]
        conditions=[]
        for r in rows:
            for st in STATES:
                c=dict(r,state=st,since_takeover=1,moves=5,stream_history=1,stream_original=0)
                for a in LABELS:
                    y=int(a=='chosen' or st==STATES[0] and a=='history' or st==STATES[1] and a=='original')
                    c.update({a:y,a+'_arm':'history',a+'_spl':float(y)})
                    if a in ARMS:c.update({a+'_forward':0,a+'_progress16':0})
                conditions.append(c)
        v=summarize(rows,conditions,dev.YAW)
        self.assertEqual(v['interaction']['delta_sr'],2)
        self.assertEqual(v['interaction']['p_scene'],1)
        self.assertEqual(v['paired']['history']['delta_sr'],.5)


if __name__=='__main__':main()

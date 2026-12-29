"""Counterfactual input branches, same real expert on identical development prefixes."""
from pathlib import Path
import os,sys,json,shutil,subprocess
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from pairs import ROOT, OUT, signature, trace, events,read
sys.path.insert(0,str(ROOT))
from scripts.run_evo_recovery import parse, model_environment,model_python,model_root,cohort,World,Experts,Episode
from core.evo_recovery.service import reserve
from core.evo_recovery.memory import save

class Branch(Episode):
    thumbnails=False
    version='M192-one-edit'
    def _boundary(self,frame,kind):
        self.trace.event('boundary',frame=frame,name=kind)
    def _branch(self,plan,reviews,label,point):
        ref=point['source']
        f=self.trace.frame
        assert signature(ref,f,*trace(events(ref)))==signature(self.trace.root,f,*trace(events(self.trace.root))), 'Prefix changed'
        info=point['info']
        ans=info['reply']['answer']
        lock=dict(target=dict(id=ans['goal']-1,span=info['reply']['data']['goals'][ans['goal']-1]),
                  release=False,evidence=info['reply']['frames'],support=[ans['evidence']])
        review=dict(observed_at=f,decided_at=f,verdict='off')
        draft=dict(options={'C':dict(instruction=point['command'],history=[])})
        return self._decide(plan,[review],lock,'C',draft)

def main():
    a=parse()
    assert a.ids==(HERE.parent/'development.txt').read_text().split() and a.seed==100 and a.budget==500
    if not a.worker:
        env=model_environment(a.expert,a.gpu)
        env['CUDA_VISIBLE_DEVICES']=subprocess.check_output(['nvidia-smi','-i',str(a.gpu),'--query-gpu=uuid','--format=csv,noheader'],text=True).strip()
        os.chdir(model_root(a.expert))
        os.execve(model_python(a.expert),[str(model_python(a.expert)),'-Bu',str(HERE/'branch.py'),*sys.argv[1:],'--worker'],env)
    import habitat
    cfg,ds=cohort(a)
    with reserve(a.gpu,16000 if a.expert=='asenavln' else 30000):
        out=a.output
        out.mkdir(exist_ok=False)
        shutil.copytree(ROOT/'core/evo_recovery',out/'source',ignore=shutil.ignore_patterns('__pycache__'))
        for fp in HERE.glob('*.py'):shutil.copy(fp,out/'source')
        expert=Experts(a.expert,a.seed)
        with habitat.Env(config=cfg,dataset=ds) as env:
            for ep in ds.episodes:
                key=str(ep.episode_id)
                file=OUT/'one_edit'/(a.expert+'-'+key+'.json')
                if not file.exists():continue
                info=read(file)
                a.at=info['frame']
                a.mode='pairs'
                for command in dict.fromkeys(info['choices'].values()):
                    labels=[k for k,c in info['choices'].items() if c==command]
                    dest=out/('episode-'+key)/labels[0]
                    src=OUT/('h9-full-'+a.expert)/('episode-'+key)
                    assert info['reply']['data']['original']==ep.instruction.instruction_text
                    point=dict(source=src,info=info,command=command)
                    result=Branch(dest,World(env,ep,a.seed),expert,None,None,a).run('C',point)
                    save(dest/'labels.json',labels)
                    print('DONE',key,labels,result['success'],result['spl'],result['steps'],flush=True)
                    if a.expert=='streamvln':
                        import torch
                        torch.cuda.empty_cache()
if __name__=='__main__':main()

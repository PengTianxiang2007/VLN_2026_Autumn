"""Development-only diagnostic. Give both terminal readers identical pre-STOP histories."""
from experiment import OUT,G,load,tag,panels,save
from inputs_only import TextCase
class FrozenPrefix(TextCase):
    def claim(self):
        if not super().claim():return False
        key=tag(self.c)
        assert key in panels['dev'] and self.folder.parent.parent==OUT/'diagnostic'
        prefix=OUT.with_name(G.name)/'fixed10'/key
        # Never load a reference STOP answer into the model input. Only take the
        # intermediate calls which the original, unmodified controller would have made.
        for i,path in enumerate(sorted(prefix.glob('call-*.json'))):
            r=load(path)
            question=r['input']
            if question['kind'] in ('stage','approach') or question['data'].get('proposed_stop'):break
            if len(self.records)>i:
                assert self.records[i]['answer']==r['answer']
                continue
            assert len(self.records)==i
            r['prefix_source']=str(path.relative_to(OUT.parent))
            save(self.folder/path.name,r)
            self.records.append(r)
        return True

"""Save the precise locked files privately and a portable inference-only subset locally."""
import hashlib,json,subprocess,zipfile
from pathlib import Path
from cohort_night import HERE,ROOT,OUT
import holdout


def archive():
    record=holdout.check()
    version=record['method']
    private=OUT/'frozen_sources.zip'
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    source=record['sources']
    with zipfile.ZipFile(private,'x',zipfile.ZIP_DEFLATED) as z:
        for src in sorted(source):
            z.write(ROOT/src,src)
        z.write(holdout.LOCK,'locked.json')
        z.writestr('HEAD.txt',head+'\n')
    with zipfile.ZipFile(private) as z:
        assert all(hashlib.sha256(z.read(name)).hexdigest()==digest for name,digest in source.items())
    # Only the current opt-in detector and the structured and simple controls are portable.
    bundle=Path('/mnt/data')/('EvoRecoveryNav_'+version+'_supervisor.zip')
    names=[s for s in source if s.startswith(('core/','scripts/'))]
    readme=('# EvoRecoveryNav '+version+'\n\n'
            '仅含监督器和轻量对照，运行前请看随附的离线输入格式。原项目的所有版本名均保留在命令帮助中。'
            '本压缩包包含 M13-simple、M15、M16、M17、M39、M119、M181、M189、M190、M191 和 M192 所需的源文件。'
            '模型权重、vLLM 服务、模板、录制和研究用数据集需另备。路径均相对于解压目录。\n\n'
            + (HERE/'implementation.md').read_text().replace('METHOD_ID',version).split('### 11.2')[0])
    with zipfile.ZipFile(bundle,'w',zipfile.ZIP_DEFLATED) as z:
        for src in names:z.write(ROOT/src,src)
        z.writestr('checksums.json',json.dumps({s:source[s] for s in names},indent=2))
        z.writestr('README.md',readme)
    with zipfile.ZipFile(bundle) as z:
        assert all(hashlib.sha256(z.read(s)).hexdigest()==source[s] for s in names)
    print(head,private.name,holdout.sha(private),bundle.name,bundle.stat().st_size)


if __name__=='__main__':archive()

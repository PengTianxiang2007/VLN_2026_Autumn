"""Translate unique display lines on CPU, retaining original bank files verbatim."""
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[6]
RUN = ROOT / 'outputs' / Path(__file__).resolve().parents[2].relative_to(ROOT / 'experiments')
OUT = RUN / 'exports/rounds_1_9'
def lines(s):
    return s.replace('\\n', '\n').splitlines()

def pieces(line):
    # Keep route encodings out of machine translation.
    return re.split(r'(`[^`]*`|(?:(?:[FLR]\d+|STOP)[ /→-]+){2,}(?:[FLR]\d+|STOP)|(?<=[.!?])\s+(?=[A-Z“])|\s*\|\s*)', line)

def vocabulary():
    values = set()
    for i in range(10):
        bank = RUN / 'banks' / f'W{i}'
        for f in (bank / 'files').rglob('*.md'):
            values.update(lines(f.read_text()))
        values.add(json.loads((bank/'revision.json').read_text()).get('summary',''))
    return sorted(values)

def main():
    import ctranslate2
    from transformers import MarianTokenizer
    models = Path(os.environ['VLN_RESOURCE_ROOT'])/'models'
    tokenizer = MarianTokenizer.from_pretrained(str(models/'opus-mt-en-zh'))
    engine = ctranslate2.Translator(str(models/'opus-mt-en-zh-ct2'),device='cpu',compute_type='int8',inter_threads=4,intra_threads=2)
    OUT.mkdir(exist_ok=True,parents=True)
    cache = OUT/'translations.json'
    translated = json.loads(cache.read_text()) if cache.exists() else {}
    parts = {p.strip() for l in vocabulary() for p in pieces(l) if re.search('[a-z]{2}',p) and not p.startswith('`')}
    tasks = sorted(parts-translated.keys(),key=len)
    def tokens(p):
        return tokenizer.convert_ids_to_tokens(tokenizer(p)['input_ids'])
    for off in range(0,len(tasks),96):
        group=tasks[off:off+96]
        inputs=[tokens(x) for x in group]
        assert max(map(len,inputs))<512
        rs=engine.translate_batch(inputs,beam_size=2,max_batch_size=12,max_decoding_length=400,repetition_penalty=1.02)
        for p,row in zip(group,rs):
            translated[p]=tokenizer.spm_target.decode(row.hypotheses[0])
        tmp=cache.with_suffix('.tmp')
        tmp.write_text(json.dumps(translated,ensure_ascii=False))
        tmp.replace(cache)
        print(off+len(group),len(tasks),flush=True)
if __name__=='__main__':main()

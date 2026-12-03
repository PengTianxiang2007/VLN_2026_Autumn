"""Select one prompt per segment using the instruction and progress already in the request."""
import fcntl
import getpass
import shutil
import sys
from pathlib import Path

import run as campaign

engine=campaign.engine
original=engine.review_segment

def staged_review(key,prompt,cap,instruction,progress,a,b,folder):
    # This condition uses only strings already in the original model input.
    if progress and progress==instruction:
        prompt=(folder.parents[1]/'completed_prefix_prompt.txt').read_text()
    return original(key,prompt,cap,instruction,progress,a,b,folder)

def run_round(name,key,tasks):
    suffix=campaign.HERE/(name+'_completed.txt')
    if not suffix.is_file():raise ValueError('Missing completed-prefix prompt')
    original_save=engine.save
    def save(path,obj):
        if path.name=='protocol.json':
            shutil.copyfile(suffix,path.parent/'completed_prefix_prompt.txt')
            obj=dict(obj,completed_prompt_sha256=engine.digest(suffix),selection='completed_instruction_at_start equals original_instruction, and is nonempty',selection_runner_sha256=engine.digest(Path(__file__)))
        original_save(path,obj)
    engine.save=save
    engine.review_segment=staged_review
    try:campaign.one_round(name,key,tasks)
    finally:engine.save=original_save;engine.review_segment=original

if __name__=='__main__':
    tasks=engine.read(campaign.HERE/'sample.json')['tasks']
    key=getpass.getpass('Official DeepSeek credential: ')
    with (campaign.OUT/'campaign.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        name=sys.argv[1]
        while name and name!='done':
            run_round(name,key,tasks)
            try:name=input('Next staged round or done: ').strip()
            except EOFError:break

"""Use the final-location prompt only when scoring the actual terminal observation."""
import fcntl
import getpass
import shutil
import sys
from pathlib import Path

import run as campaign


def main():
    tasks = campaign.engine.read(campaign.HERE / 'sample.json')['tasks']
    terminal_by_capture = {
        (campaign.ROOT / task['capture']).resolve(): task['terminal'] for task in tasks
    }
    key = getpass.getpass('Official DeepSeek credential: ')
    engine = campaign.engine
    original_review = engine.review_segment
    original_save = engine.save

    with (campaign.OUT / 'campaign.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        name = sys.argv[1]
        while name and name != 'done':
            terminal_file = campaign.HERE / (name + '_terminal.txt')
            terminal_prompt = terminal_file.read_text()

            def review(key, prompt, cap, instruction, progress, a, b, folder):
                if b == terminal_by_capture[Path(cap).resolve()]:
                    prompt = terminal_prompt
                return original_review(key, prompt, cap, instruction, progress, a, b, folder)

            def save(path, obj):
                if path.name == 'protocol.json':
                    shutil.copyfile(terminal_file, path.parent / 'terminal_prompt.txt')
                    obj = dict(obj, selection='terminal observation only',
                               terminal_prompt_sha256=engine.digest(terminal_file),
                               selection_runner_sha256=engine.digest(Path(__file__)))
                original_save(path, obj)

            engine.review_segment = review
            engine.save = save
            try:
                campaign.one_round(name, key, tasks)
            finally:
                engine.review_segment = original_review
                engine.save = original_save
            try:
                name = input('Next terminal round or done: ').strip()
            except EOFError:
                break


if __name__ == '__main__':
    main()

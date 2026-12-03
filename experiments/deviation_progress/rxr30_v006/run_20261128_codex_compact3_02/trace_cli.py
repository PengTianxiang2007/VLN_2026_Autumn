"""Pass the CLI stream through byte-for-byte and timestamp received JSON lines."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time


def main():
    with Path(sys.argv[1]).open('x', buffering=1) as log:
        started = time.monotonic()
        def mark(event, item=None):
            row = dict(event=event, elapsed_seconds=round(time.monotonic() - started, 6),
                       utc=datetime.now(timezone.utc).isoformat())
            if item:
                row['item'] = item
            print(json.dumps(row), file=log)

        mark('cli.launch')
        with subprocess.Popen(sys.argv[2:], stdout=subprocess.PIPE) as child:
            for line in child.stdout:
                try:
                    event = json.loads(line)
                except ValueError:
                    event = {}
                mark(event.get('type', 'stdout'), event.get('item', {}).get('type'))
                sys.stdout.buffer.write(line)
                sys.stdout.buffer.flush()
            rc = child.wait()
        mark('cli.exit')
    return rc


if __name__ == '__main__':
    raise SystemExit(main())

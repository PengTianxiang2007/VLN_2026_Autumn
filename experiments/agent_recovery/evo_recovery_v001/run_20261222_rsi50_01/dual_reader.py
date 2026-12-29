"""CPU-only client for an idle LocalReader channel. Reuse the identical M192 protocol."""
import json
import os
from pathlib import Path
import sys
import time
import traceback

if __name__=='__main__':
    stream=sys.stdout
    sys.stdout=sys.stderr
    sys.path.insert(0,str(Path(__file__).resolve().parents[4]))
    from core.evo_recovery.m192_client import serve
    port=int(sys.argv[1])
    Path(sys.argv[2]).write_text(str(os.getpid()))
    for line in sys.stdin:
        try:
            serve(port,[line],stream)
            print(time.strftime('%FT%TZ',time.gmtime()),'response from',port,flush=True)
        except Exception as error:
            # A failed request must wake the existing caller and fail its validation.
            # Do not fabricate an observation, substitute a verdict, or change the policy.
            traceback.print_exc()
            print(json.dumps(dict(error=type(error).__name__)),file=stream,flush=True)

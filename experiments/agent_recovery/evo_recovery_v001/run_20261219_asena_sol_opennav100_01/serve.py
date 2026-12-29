"""Own one local OpenAI-compatible endpoint for the duration of the experiment."""
import sys, os
from pathlib import Path
from urllib.parse import urlparse
sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from core.evo_recovery.service import local_server

dest = Path(sys.argv[2])
dest.mkdir(parents=True, exist_ok=False)
with local_server(int(sys.argv[1]), "route53-qwen27b", dest, max_seqs=14,
                  kv_bytes=10*1024**3, eager_read=True) as endpoint:
    print(f'owner {os.getpid()} {endpoint}', flush=True)
    (dest / 'port').write_text(str(urlparse(endpoint).port))
    input('Press enter to stop this local service.\n')

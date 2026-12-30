"""Publish only the built static resources via the repository's Windows IIS publisher."""
from source import *
import sys
sys.path.insert(0,str(ROOT/'scripts'))
import publish_visualization
if __name__=='__main__':
    release=sys.argv[1]
    verify=sys.argv[2:]==['--verify-only']
    entries=read(DEST/'publish_assets.json')
    assert len(entries)==len(set(entries)) and 'StreamVLN_V3B_RxR_30.zip' in entries
    assert all(name in ('app.js','data.js','style.css','map.js','StreamVLN_V3B_RxR_30.zip') or
               (name.startswith('blocks/') and name.endswith('.js')) for name in entries)
    sys.argv=['publish_visualization','--html',str(SITE/'index.html'),'--name',release]
    for a in entries:sys.argv.extend(['--asset',a])
    if verify:sys.argv.append('--verify-only')
    credentials=ROOT/'core/visualization_publish_credentials.json'
    original=ROOT.parents[1]/'worktrees/vln-rxr-online-e3c1c5b/core/visualization_publish_credentials.json'
    linked=False
    if not credentials.exists() and original.is_file():
        credentials.symlink_to(original)
        linked=True
    try:
        publish_visualization.main()
    finally:
        if linked and credentials.is_symlink() and credentials.resolve()==original.resolve():
            credentials.unlink()

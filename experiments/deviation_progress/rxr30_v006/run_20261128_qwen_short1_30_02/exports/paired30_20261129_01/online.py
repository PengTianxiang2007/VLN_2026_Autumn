"""Reuse published RxR images and assemble the original offline ZIP in the browser."""
import base64
import json
import shutil
import struct
from zipfile import ZipFile

from build import ARCHIVE, DEST, ROOT

ONLINE = DEST / 'online'
MEDIA_URL = '../rxr30_sampler_v002_active_map_20261127_01/'
MEDIA_RECEIPT = ROOT / 'outputs/visualization_publishing/publish_20261127_140139_132179/publication.json'
FIRST_RECEIPT = ROOT / 'outputs/visualization_publishing/publish_20261129_130257_119336/publication.json'


def main():
    published = json.loads(MEDIA_RECEIPT.read_text())
    assert published['phase']=='published' and published['remote_sha256_verified']
    known = {f['path']:f['sha256'] for f in published['files']}
    for f in json.loads(FIRST_RECEIPT.read_text())['files']:
        if f['path'].startswith('assets/'):
            assert f['sha256'] == known[f['path']]
    ONLINE.mkdir(exist_ok=False)
    source = (DEST/'index.html').read_text()
    page = source.replace('"assets/"',json.dumps(MEDIA_URL+'assets/')).replace("'assets/'",repr(MEDIA_URL+'assets/'))
    page = page.replace('</body>','<script src="download.js"></script></body>')
    page = page.replace('href="'+ARCHIVE+'" download','href="#download"')
    (ONLINE/'index.html').write_text(page)
    shutil.copyfile(DEST/'index.html',ONLINE/'offline-index.html')
    shutil.copyfile(DEST/'cases.js',ONLINE/'cases.js')
    # Store only ZIP metadata. RGB and maps are fetched from the existing, hash-matched release.
    parts = []
    with ZipFile(DEST/ARCHIVE) as archive, (DEST/ARCHIVE).open('rb') as raw:
        for entry in archive.infolist():
            assert entry.compress_type == 0 and entry.flag_bits & 8 == 0
            raw.seek(entry.header_offset)
            header = raw.read(30)
            name, extra = struct.unpack_from('<HH',header,26)
            header += raw.read(name+extra)
            url = ('offline-index.html' if entry.filename=='index.html' else
                   MEDIA_URL+entry.filename if entry.filename.startswith('assets/') else entry.filename)
            parts.append([base64.b64encode(header).decode(),url,entry.file_size])
        assert raw.tell()+entry.file_size==archive.start_dir
        raw.seek(archive.start_dir)
        end = base64.b64encode(raw.read()).decode()
    (ONLINE/'zip-layout.json').write_text(json.dumps(dict(entries=parts,end=end,filename=ARCHIVE),separators=(',',':')))
    shutil.copyfile(__file__.replace('online.py','download.js'),ONLINE/'download.js')
    (ONLINE/'online_manifest.json').write_text(json.dumps(dict(html='index.html',assets=['offline-index.html','cases.js','zip-layout.json','download.js'])))


if __name__=='__main__':
    main()

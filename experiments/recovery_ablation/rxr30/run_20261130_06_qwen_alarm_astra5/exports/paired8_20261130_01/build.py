"""Export the frozen two-batch recovery replay; run from the repository root."""
import base64
import hashlib
import json
import math
import os
import shutil
import struct
import zipfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = Path.cwd()
RUNS = ROOT / 'outputs/recovery_ablation/rxr30'
BATCHES = ['run_20261130_05_qwen_alarm_astra3', 'run_20261130_06_qwen_alarm_astra5']
BASE = ROOT / 'outputs/crossing_analysis/rxr_seed2_400/run_20261123_01/exports/sampler_v002_active_20261127_01'
QWEN = 'deviation_progress/rxr30_v006/run_20261128_qwen_short1_30_02/exports/paired30_20261129_01'
DEST = RUNS / BATCHES[1] / 'exports' / HERE.name
ARCHIVE = 'rxr_qwen_astra_recovery8.zip'
RECEIPT = ROOT / 'outputs/visualization_publishing/publish_20261127_140139_132179/publication.json'
FINAL_ZH = {
    '1825': '我在厨房楼梯处回到了正确路线，爬上阁楼，经过柜子，在较远的那张单人床床尾停下。任务结束时还剩 121 次移动。',
    '6858': '我回到了正确路线，在蓝色垫子前停下，面朝带有板条的前门。执行了 63 次恢复移动后，任务结束。',
    '2978': '我经过了右侧的长桌，进入洗手间，然后面朝洗手池和镜子停下。垫子在最后的相机视野之外，所以我无法确认自己离它的确切距离。',
    '3998': '无法继续：我用完了全部 240 次移动，最后停在楼上阁楼栏杆旁、靠近扶手椅的位置。我没有下楼。还没有完成经过沙发和黑色台灯、最后在轮状物体前停下的这段路线。',
    '3420': '我回到了正确路线，在窗前停下，壁炉和带框肖像在机器人左侧。楼梯上掉头的位置是估计的，因为在相机画面中很难辨认确切的第三级踏步。',
    '8272': '机器人在洗衣房入口停下，面向两台前开门式机器。任务结束时还剩 68 次移动。',
    '7267': '我右转沿走廊前进，经过左侧的镜子和右侧的楼梯，进入前方的卧室。我在远处角落、玻璃门旁的奶油色扶手椅前停下，结束了任务。',
    '9387': '我爬上楼梯，进入左侧第一间卧室，确认看到了床上的条纹盖毯。我右转进入衣橱，在里面面朝搁架停下。',
}


def load_cases(path):
    cases = json.loads((path / 'cases.js').read_text().split('=', 1)[1].strip().rstrip(';'))
    return {c['id']: c for c in cases}


def pose(p):
    x, y, z, w = p['quaternion_xyzw']
    yaw = math.degrees(math.atan2(2 * (w*y + x*z), 1 - 2 * (x*x + y*y)))
    return [*p['xyz'], yaw]


def pack_images(source, target, count):
    target.mkdir(parents=True)
    for start in range(0, count, 9):
        sheet = Image.new('RGB', (1920, 1440))
        for seq in range(start, min(start + 9, count)):
            with Image.open(source / f'{seq:05d}.png') as frame:
                assert frame.size == (640, 480)
                cell = seq - start
                sheet.paste(frame, ((cell % 3) * 640, (cell // 3) * 480))
        sheet.save(target / f'{start//9}.jpg', quality=74, optimize=True)


def template():
    source = (ROOT / 'core/rxr_branch_replay.html').read_text()
    prefix = source.split('<div class="layerRow">', 1)[0]
    prefix = prefix.replace('RxR-CE 错选支路回放','RxR-CE 偏航恢复回放').replace('RxR-CE wrong-branch replay','RxR-CE deviation recovery replay')
    prefix = prefix.replace('原版 StreamVLN · 80 条明确错选中随机抽取 30 条','Qwen Crossing 报警 · GPT-6.2 Astra medium 自主恢复')
    prefix = prefix.replace('Original StreamVLN · 30 randomly sampled from 80 confirmed wrong-branch failures','Qwen Crossing alarms · Autonomous recovery by GPT-6.2 Astra medium')
    prefix = prefix.replace('RxR-CE · 错选支路回放','RxR-CE · 偏航恢复回放')
    prefix = prefix.replace('<span class="meta" id="meta">','<select id="arm" aria-label="回放版本 / Replay version"></select><span class="meta" id="meta">')
    # The map line, floor projection, heading arrow and metre scale come from the original replay.
    line = source.split('  function line(points,color,width){',1)[1].split('  if(byId("ref").checked)',1)[0]
    marker = source.split('  function marker(p,letter,color,offset){',1)[1].split('  if(byId("branch").checked)',1)[0]
    arrow = source.split('const pos=item.pose[step];',1)[1].split('\n}',1)[0]
    script = (HERE/'replay.js').read_text().replace('/* MAP_SHAPES */',
        'function line(points,color,width){'+line+'function marker(p,letter,color,offset){'+marker)
    script = script.replace('/* MAP_ARROW */',arrow)
    return prefix + (HERE/'panels.html').read_text() + '<script src="cases.js"></script><script>\n' + script + '\n</script></body></html>'


def linked(src, dst):
    try:
        os.link(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def write_online(files):
    online = DEST/'online'
    online.mkdir()
    receipt = json.loads(RECEIPT.read_text())
    assert receipt['phase'] == 'published' and receipt['remote_sha256_verified']
    prior = {f['path']: f['sha256'] for f in receipt['files']}
    upstream = '../' + receipt['name'] + '/'
    def url(name):
        if name == 'index.html':
            return 'offline-index.html'
        if name.startswith('assets/'):
            assert hashlib.sha256((DEST/name).read_bytes()).hexdigest() == prior[name]
            return upstream + name
        return name
    layout = []
    with zipfile.ZipFile(DEST/ARCHIVE, 'w', compression=zipfile.ZIP_STORED) as z:
        for name in files:
            z.write(DEST/name, name)
    with zipfile.ZipFile(DEST/ARCHIVE) as z, (DEST/ARCHIVE).open('rb') as raw:
        for f in z.infolist():
            raw.seek(f.header_offset)
            head = raw.read(30)
            n, extra = struct.unpack_from('<HH',head,26)
            head += raw.read(n+extra)
            layout.append([base64.b64encode(head).decode(),url(f.filename),f.file_size])
        raw.seek(z.start_dir)
        end = base64.b64encode(raw.read()).decode()
    (online/'zip-layout.json').write_text(json.dumps(dict(entries=layout,end=end,filename=ARCHIVE),separators=(',',':')))
    shutil.copyfile(ROOT/'experiments'/QWEN/'download.js', online/'download.js')
    linked(DEST/'index.html', online/'offline-index.html')
    page = (DEST/'index.html').read_text().replace('const originalMedia = "assets/";', 'const originalMedia = '+json.dumps(upstream+'assets/')+';')
    assert upstream in page
    link = '<p><a id="download" href="#download" data-zh="下载这 8 条离线回放（ZIP）" data-en="Download all eight replays (ZIP)"></a></p>'
    page = page.replace('</main>', link+'</main>').replace('</body>', '<script src="download.js"></script></body>')
    (online/'index.html').write_text(page)
    for name in files:
        if name.startswith('recovery/') or name == 'cases.js':
            dst = online/name
            dst.parent.mkdir(exist_ok=True,parents=True)
            linked(DEST/name, dst)
    assets = sorted(str(p.relative_to(online)) for p in online.rglob('*') if p.is_file() and p.name!='index.html')
    (online/'online_manifest.json').write_text(json.dumps(dict(html='index.html',assets=assets)))


def main():
    baseline, qwen = load_cases(BASE), load_cases(ROOT/'outputs'/QWEN)
    DEST.mkdir(parents=True, exist_ok=False)
    cases = []
    for batch in BATCHES:
        manifest = json.loads((RUNS/batch/'manifest.json').read_text())
        assert manifest['seed'] == 100
        for eid, config in manifest['episodes'].items():
            d = RUNS/batch/eid
            b, q = baseline[eid], qwen[eid]
            r = q['methods'][0]
            score = json.loads((d/'result.json').read_text())
            placement = json.loads((d/'placement.json').read_text())
            alarm = config['alarm_available_frame']
            assert placement['verified'] and placement['frame'] == alarm == r['ready']
            assert [r['from'],r['to']] == config['interval'] and r['from'] == config['suggested_frame']
            assert math.dist(placement['pose']['xyz'], b['pose'][alarm][:3]) < .001
            assert score['episode_id'] == eid and config['original'] == score['original']
            path = [pose(placement['pose'])]
            actions = [['handoff',0]]
            for row in map(json.loads,(d/'calls.jsonl').read_text().splitlines()):
                assert row['result']['sequence'] == len(path)
                assert math.dist(row['before']['xyz'], path[-1][:3]) < .001
                action = row['action'] or row['method']
                assert action in {'observe','forward','turn_left','turn_right','finish_return'}
                path.append(pose(row['after']))
                actions.append([action, row['result']['movements']])
            assert actions[-1][1] == score['moves']
            nodes = r['nodes']
            assert [n['frame'] for n in nodes] == [t['current_frame'] for t in r['turns']]
            original_dir = DEST/'assets'/eid
            original_dir.mkdir(parents=True)
            for name in ['floor.png', *(f'{i}.jpg' for i in range((len(b['pose'])+8)//9))]:
                linked(BASE/'assets'/eid/name,original_dir/name)
            pack_images(d/'frames', DEST/'recovery'/eid,len(path))
            cases.append({**{k:b[k] for k in ('id','pose','ref','goal','instruction','floor','scene')},
                          'number':q['number'], 'review':{k:r[k] for k in ('from','to','ready','target','nodes','turns')},
                          'path':path,'actions':actions,'cap':manifest['cap'],'scores':{k:score[k] for k in ('success','spl','original','moves','stop_reason','distance')},
                          'final':[FINAL_ZH[eid],(d/'final.txt').read_text().strip()]})
    cases.sort(key=lambda c:c['number'])
    assert len(cases)==len({c['id'] for c in cases})==8
    (DEST/'cases.js').write_text('const CASES = '+json.dumps(cases,ensure_ascii=False,separators=(',',':'))+';')
    (DEST/'index.html').write_text(template())
    files = sorted(str(p.relative_to(DEST)) for p in DEST.rglob('*') if p.is_file())
    write_online(files)
    print(DEST, flush=True)


if __name__ == '__main__':
    main()

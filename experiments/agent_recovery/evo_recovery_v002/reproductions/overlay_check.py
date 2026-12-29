"""Read-only verification of the source increment and optional existing dependencies."""
import argparse
import csv
import hashlib
from pathlib import Path

HERE=Path(__file__).resolve().parent


def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def rows(name):
    with (HERE/name).open() as f:data=list(csv.DictReader(f))
    if not data or len(set(q['path'] for q in data))!=len(data):raise ValueError('File list is empty or duplicated')
    for q in data:
        p=Path(q['path'])
        if p.is_absolute() or '..' in p.parts:raise ValueError('Unexpected relative path')
    return data


def verify(root,meta):
    bad=[]
    for r in meta:
        f=root/r['path']
        if not f.is_file():bad.append(('missing',r['path']))
        elif digest(f)!=r['sha256']:bad.append(('different',r['path']))
    for state,f in bad:print(state,f)
    return len(bad)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--checkout',type=Path)
    args=parser.parse_args()
    meta=rows('manifest.csv')
    if verify(HERE,meta):raise SystemExit('Incomplete or modified package')
    print('Verified',len(meta),'files')
    if args.checkout:
        prereq=rows('prerequisites.csv')
        n=verify(args.checkout,prereq)
        for q in meta:
            p=Path(q['path'])
            if p.parts[0]!='VLN_2026_Autumn':continue
            dst=args.checkout/p.relative_to('VLN_2026_Autumn')
            if dst.exists() and (not dst.is_file() or digest(dst)!=q['sha256']):
                print('conflict',dst)
                n+=1
        if n:raise SystemExit('Check the printed dependencies or conflicting files')
        print('Matched',len(prereq),'existing source files. No conflicting increment.')

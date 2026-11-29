#!/usr/bin/env python3
"""Marionette 1.8.2: copies in Google Drive of the files named in items (2026-11-27).

The file bytes never pass through the model's context: a run stages the file into its session, then uploads it with
the Google Drive connector's create_file and a file reference (sha256:<hex>:<path>), which the app fills in.

  python3 tools/drive_files.py pending [--panel view/panel_data.json]
      files named in panel items whose current content has no copy in Drive yet (JSON list: path, rel, sha256, bytes)
  python3 tools/drive_files.py add --rel REL --sha256 HEX --id DRIVE_ID --url VIEW_URL
      records the uploaded copy (data/drive_files.tsv, append-only; the newest row for a path wins)
  python3 tools/drive_files.py map
      JSON {rel: {"url", "sha256", "uploaded"}} of the newest copy of each file
Folder in Drive: state.json drive_files.folder_id ("Marionette files").
"""
import argparse, datetime, hashlib, json, os, sys

REG = 'data/drive_files.tsv'
ROOT = os.path.abspath(os.path.join(os.getcwd(), '..', '..'))   # the connected Cowork folder


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def rows():
    if not os.path.exists(REG):
        return []
    out = []
    for ln in open(REG, encoding='utf-8'):
        p = ln.rstrip('\n').split('\t')
        if len(p) >= 5 and p[0] != 'uploaded':
            out.append({'uploaded': p[0], 'rel': p[1], 'sha256': p[2], 'id': p[3], 'url': p[4]})
    return out


def newest():
    m = {}
    for r in rows():
        m[r['rel']] = r
    return m


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest='cmd', required=True)
    p1 = sp.add_parser('pending'); p1.add_argument('--panel', default='view/panel_data.json')
    p2 = sp.add_parser('add')
    for a in ('--rel', '--sha256', '--id', '--url'):
        p2.add_argument(a, required=True)
    sp.add_parser('map')
    a = ap.parse_args()
    if a.cmd == 'map':
        print(json.dumps({k: {'url': v['url'], 'sha256': v['sha256'], 'uploaded': v['uploaded']} for k, v in newest().items()},
                         ensure_ascii=False, indent=1)); return 0
    if a.cmd == 'add':
        if not a.url.startswith('https://') or len(a.sha256) != 64:
            print(json.dumps({'refused': 'url must be https and sha256 64 hex'})); return 2
        new = not os.path.exists(REG)
        with open(REG, 'a', encoding='utf-8') as f:
            if new:
                f.write('uploaded\trel\tsha256\tdrive_id\turl\n')
            f.write('\t'.join([datetime.datetime.now().strftime('%Y-%m-%d %H:%M'), a.rel, a.sha256, a.id, a.url]) + '\n')
        print(json.dumps({'recorded': a.rel})); return 0
    data = json.load(open(a.panel, encoding='utf-8'))
    have, out, seen = newest(), [], set()
    for k, v in data.items():
        if not isinstance(v, list):
            continue
        for it in v:
            for fi in (it.get('files') or []) if isinstance(it, dict) else []:
                rel = fi.get('rel')
                if not rel or rel in seen:
                    continue
                seen.add(rel)
                full = os.path.join(ROOT, rel)
                if not os.path.isfile(full):
                    continue
                h = sha(full)
                if have.get(rel, {}).get('sha256') == h:
                    continue
                out.append({'rel': rel, 'stage_path': fi.get('path'), 'sha256': h, 'bytes': os.path.getsize(full),
                            'item': it.get('id')})
    print(json.dumps(out, ensure_ascii=False, indent=1)); return 0


if __name__ == '__main__':
    sys.exit(main())

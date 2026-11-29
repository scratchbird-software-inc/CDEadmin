#!/usr/bin/env python3
"""Dump the demonstration application's tree, node by node, so two commits can be compared.

It signs in to the running demo (``demo.sh up``), opens each engine's first database and follows every node's
``children_url`` breadth first, down to a depth and a per-level node limit, writing one JSON file per engine. Run it
on two commits and diff the files: the tree a person sees must not change when the code that builds it is made
faster.

    python tools/development/demo_tree_snapshot.py OUT_DIR [engine ...] [--depth 4] [--limit 25]

The credentials are the demonstration ones in tools/reference_engine_demos/README.md.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

if __package__:
    from .demo_open_benchmark import BASE, ENGINES, login
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from demo_open_benchmark import BASE, ENGINES, login


def canonical(node):
    """One node as stable text; ids derived from navigator state are stable, so they are kept."""
    return json.dumps(node, sort_keys=True, ensure_ascii=False, separators=(',', ':'))


def crawl(session, engine, depth, limit, base=BASE):
    reply = session.get(f'{base}/browser/engine_type/children/1/{engine}')
    server = reply.json()['data'][0]
    server_id = server['_id']
    session.post(f'{base}/browser/server/verify_endpoint/1/{server_id}', json={})
    reply = session.get(f'{base}/browser/server/children/1/{server_id}')
    pending = [((), node) for node in reply.json()['data'] if node.get('children_url')]
    pending = pending[:1]
    rows = []
    seen = set()
    while pending:
        trail, node = pending.pop(0)
        label = node.get('label', '')
        here = trail + (label,)
        digest = hashlib.sha256(canonical(node).encode('utf-8')).hexdigest()[:16]
        rows.append({'path': list(here), 'type': node.get('_type'), 'digest': digest,
                     'has_children': bool(node.get('children_url')), 'node': node})
        url = node.get('children_url')
        if not url or len(here) > depth or url in seen:
            continue
        seen.add(url)
        reply = session.get(base + url)
        if reply.status_code != 200:
            rows.append({'path': list(here) + ['<error>'], 'status': reply.status_code,
                         'message': reply.text[:200]})
            continue
        children = reply.json().get('data') or []
        expandable = [child for child in children if child.get('children_url')]
        rows.extend({'path': list(here) + [child.get('label', '')], 'type': child.get('_type'),
                     'digest': hashlib.sha256(canonical(child).encode('utf-8')).hexdigest()[:16],
                     'has_children': bool(child.get('children_url')), 'node': child}
                    for child in children)
        pending.extend((here, child) for child in expandable[:limit])
    return rows


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('out_dir')
    parser.add_argument('engines', nargs='*', default=list(ENGINES))
    parser.add_argument('--depth', type=int, default=4)
    parser.add_argument('--limit', type=int, default=25, help='children followed per node')
    parser.add_argument('--base', default=BASE)
    options = parser.parse_args(arguments)
    out = Path(options.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    session = login(options.base)
    for engine in options.engines:
        rows = crawl(session, engine, options.depth, options.limit, options.base)
        # Child order within a level is part of what a person sees; the file keeps it.
        (out / f'{engine}.json').write_text(json.dumps(rows, indent=1, sort_keys=True, ensure_ascii=False),
                                            encoding='utf-8')
        print(f'{engine}: {len(rows)} nodes')
    return 0


if __name__ == '__main__':
    sys.exit(main())

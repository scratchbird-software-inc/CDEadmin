#!/usr/bin/env python3
"""Fill ``qualifiers.operations`` in ui_descriptors/operation_icons.json.

Where several operation ids would get the same composed icon, the first word that tells an id from the others and is a
qualifier word gives it a qualifier class. Run it after changing operations.json or the word lists; the test
``test_operation_icons.py`` fails when the file is not current.   Usage: tools/generate_operation_qualifiers.py [--check]
"""
import glob
import json
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'web')
sys.path.insert(0, ROOT)

from pgadmin.cdeadmin import operation_icons  # noqa: E402

PATH = os.path.join(ROOT, 'pgadmin', 'cdeadmin', 'ui_descriptors', 'operation_icons.json')


def compute(operations, base_key, words):
    groups = {}
    for operation_id, kind in operations:
        groups.setdefault(base_key(operation_id, kind), set()).add(operation_id)
    out = {}
    for key in sorted(groups):
        ids = sorted(groups[key])
        if len(ids) < 2:
            continue
        tokens = {i: re.split(r'[_\-]', i.lower()) for i in ids}
        common = set.intersection(*(set(t) for t in tokens.values()))
        for i in ids:
            if i in out:
                continue
            subject = operation_icons.subject_class(i)
            for word in tokens[i][1:]:
                # the verb word and a word that only repeats the subject say nothing new
                if (word not in common and word in words and words[word] != subject
                        and operation_icons._doc()['subjects']['words'].get(word) != subject):
                    out[i] = words[word]
                    break
    return dict(sorted(out.items()))


def operations():
    for path in sorted(glob.glob(os.path.join(ROOT, 'pgadmin', 'cdeadmin', 'ui_descriptors', '*', 'operations.json'))):
        for o in json.load(open(path, encoding='utf-8'))['operations']:
            yield o['operation_id'], o['resource_kind']


def main():
    doc = json.load(open(PATH, encoding='utf-8'))
    operation_icons._DOC = {**doc, 'qualifiers': {**doc['qualifiers'], 'operations': {}}}
    result = compute(list(operations()), operation_icons.operation_icon_key, doc['qualifiers']['words'])
    if '--check' in sys.argv:
        return 0 if result == doc['qualifiers']['operations'] else 1
    doc['qualifiers']['operations'] = result
    json.dump(doc, open(PATH, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    open(PATH, 'a').write('\n')
    print(len(result), 'operations get a qualifier')
    return 0


if __name__ == '__main__':
    sys.exit(main())

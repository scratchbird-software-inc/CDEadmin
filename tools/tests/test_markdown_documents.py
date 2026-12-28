"""Markdown documents of a project (docs/DESIGN_PLANNING.md DP-DOC-04, 05, 07, DP-D3, DP-D23): the safe reading of the text, links that resolve or are broken, the asset check,
publishing through the Reporting writers (the files opened as the formats they claim to be), search, and the routes over the real design store."""

from __future__ import annotations

import base64
import io
import json
import zipfile

from flask import Flask
import pytest

from pgadmin.cdeadmin.design_store import DesignStore, StoreDDNProcess, init_routes_app
from pgadmin.cdeadmin.design_store import data_dictionary as dd
from pgadmin.cdeadmin.design_store import documents as docs
from pgadmin.cdeadmin.design_store.erd_extensions import import_erd_external
from pgadmin.cdeadmin.workspace import markdown_documents as md
from pgadmin.cdeadmin.workspace.assets import ProjectAssetError, validate_asset_request

TEXT = """# Shop notes

Customers pay by **card** or *invoice*; see `orders` and [the site](https://example.org/a?b=1).

- first
- second with [[model:Shop]]
  - nested

1. one
2. two

> A quoted line

```sql
SELECT 1;
```

| Name | Role |
| --- | --- |
| Ann | owner |

See [[dictionary:Shop/customers.email]], [[cube:Nowhere]], [[landscape:HQ]] and [[colour:red]].
"""


def kinds(blocks):
    return [b['t'] for b in blocks]


def test_the_text_is_read_into_blocks_and_never_into_markup():
    blocks = docs.parse(TEXT)
    assert kinds(blocks) == ['heading', 'paragraph', 'list', 'list', 'quote', 'code', 'table', 'paragraph']
    assert blocks[0]['level'] == 1 and docs.plain(blocks[0]['children']) == 'Shop notes'
    para = blocks[1]['children']
    assert [n['t'] for n in para] == ['text', 'bold', 'text', 'italic', 'text', 'code', 'text', 'link', 'text'] and para[7]['url'] == 'https://example.org/a?b=1'
    assert [i['depth'] for i in blocks[2]['items']] == [0, 0, 1] and blocks[3]['ordered'] is True
    assert blocks[5]['language'] == 'sql' and blocks[5]['text'] == 'SELECT 1;'
    assert blocks[6]['plain'] == {'columns': ['Name', 'Role'], 'rows': [['Ann', 'owner']]}
    hostile = docs.parse('<script>alert(1)</script> [x](javascript:alert(1)) [y](data:text/html,hi) ![img](https://e.org/i.png)')[0]['children']
    assert not any(n['t'] == 'link' and not n['url'].startswith('http') for n in hostile)
    assert any('javascript:alert(1)' in n.get('text', '') for n in hostile)                      # shown as text, never followed
    assert docs.outline(blocks) == [{'level': 1, 'text': 'Shop notes'}]
    assert docs.parse('') == [] and docs.parse('\n\n') == []


def test_a_link_written_in_the_text_resolves_or_is_broken_and_says_why():
    targets = docs.Targets(designs=[{'id': 'd1', 'kind': 'erd', 'title': 'Shop', 'key': 'shop'}, {'id': 'd2', 'kind': 'erd', 'title': 'Twin', 'key': 'a'}, {'id': 'd3', 'kind': 'erd', 'title': 'twin', 'key': 'b'},
                                     {'id': 'c1', 'kind': 'cube', 'title': 'Sales', 'key': 'sales'}],
                           documents=[{'asset_id': 'a1', 'name': 'Runbook', 'path': 'ops/runbook.md'}], project_id='p1',
                           dictionary=lambda design_id: [{'level': 'physical', 'kind': 'table', 'table': 'customers', 'name': 'customers', 'element_id': 't1'},
                                                         {'level': 'physical', 'kind': 'column', 'table': 'customers', 'name': 'email', 'element_id': 'c1'}])
    got = docs.resolve([('model', 'shop'), ('model', 'Twin'), ('model', 'Nope'), ('cube', 'Sales'), ('document', 'ops/runbook.md'), ('dictionary', 'Shop/customers.email'),
                        ('dictionary', 'Shop/customers'), ('dictionary', 'Shop/customers.zip'), ('dictionary', 'Ghost'), ('landscape', 'HQ'), ('colour', 'red')], targets)
    ok = {k for k, v in got.items() if v['state'] == 'ok'}
    assert ok == {'model:shop', 'cube:Sales', 'document:ops/runbook.md', 'dictionary:Shop/customers.email', 'dictionary:Shop/customers'}
    assert got['model:shop']['target'] == {'type': 'design', 'design_kind': 'erd', 'project_id': 'p1', 'design_id': 'd1'}
    assert got['dictionary:Shop/customers.email']['target']['element_id'] == 'c1'
    assert 'More than one model' in got['model:Twin']['reason'] and 'no model' in got['model:Nope']['reason'] and 'no column customers.zip' in got['dictionary:Shop/customers.zip']['reason']
    assert got['landscape:HQ']['reason'] == 'Landscapes are not built yet.' and 'not a kind of link' in got['colour:red']['reason']
    shown = docs.preview(TEXT, targets)
    assert 'cube:Nowhere' in shown['broken'] and 'landscape:HQ' in shown['broken'] and 'model:Shop' not in shown['broken'] and shown['words'] > 20


def test_a_document_is_a_project_asset_with_a_strict_content():
    good = {'asset_type': md.ASSET_TYPE, 'schema_name': md.ASSET_TYPE, 'schema_version': 1, 'name': 'Runbook', 'path': 'docs/runbook.md', 'expected_version': 0,
            'content': {'format': md.FORMAT, 'text': '# Hi\n\nText.'}}
    assert validate_asset_request(good, 'p1', 'a1')['asset_type'] == md.ASSET_TYPE
    for content, words in (({'format': md.FORMAT, 'text': 'x', 'extra': 1}, 'format and its text only'), ({'format': 'other', 'text': 'x'}, 'Unsupported document format'),
                           ({'format': md.FORMAT, 'text': 'a\x00b'}, 'null characters'), ({'format': md.FORMAT, 'text': 'x' * (md.MAX_TEXT + 1)}, 'at most 512 KiB'),
                           ({'format': md.FORMAT, 'text': 'password = hunter2'}, 'credential material')):
        with pytest.raises(ProjectAssetError, match=words):
            validate_asset_request({**good, 'content': content}, 'p1', 'a1')
    with pytest.raises(ProjectAssetError, match='Unsupported document schema'):
        validate_asset_request({**good, 'schema_name': 'x'}, 'p1', 'a1')


def test_every_publish_format_is_a_real_file_of_that_format_with_the_text_in_it():
    blocks = docs.parse(TEXT)
    links = docs.resolve(docs.refs_of(blocks), docs.Targets(designs=[{'id': 'd1', 'kind': 'erd', 'title': 'Shop'}], project_id='p1'))
    document = docs.to_report_document('Shop notes', blocks, links, author='Ann')
    out = {fmt: docs.publish(document, fmt, filename='Shop notes') for fmt in docs.PUBLISH_FORMATS}
    assert out['pdf']['data'][:5] == b'%PDF-' and out['pdf']['filename'] == 'Shop-notes.pdf'
    for fmt, member in (('docx', 'word/document.xml'), ('odt', 'content.xml')):
        with zipfile.ZipFile(io.BytesIO(out[fmt]['data'])) as z:
            body = z.read(member).decode('utf-8')
        assert 'Shop notes' in body and 'card' in body and 'broken link' in body and '•' in body and 'first' in body
    assert b'Shop notes' in out['html']['data'] and b'<script' not in out['html']['data']
    assert b'# Shop notes' in out['markdown']['data'] and out['markdown']['filename'].endswith('.md')
    with pytest.raises(docs.DocumentRefused, match='Publish as one of'):
        docs.publish(document, 'exe', filename='x')


def test_search_finds_documents_and_dictionary_descriptions_and_refuses_a_useless_query():
    documents = [{'asset_id': 'a1', 'name': 'Runbook', 'text': 'Restart the Billing service after a deploy.'}, {'asset_id': 'a2', 'name': 'Billing notes', 'text': 'nothing'}]
    models = [{'design_id': 'd1', 'title': 'Shop', 'rows': [{'kind': 'column', 'table': 'orders', 'name': 'total', 'description': 'What billing charges', 'owner': '', 'element_id': 'e1'}]}]
    found = docs.search('BILLING', documents, models)
    assert [(f['kind'], f['where']) for f in found] == [('document', 'text'), ('document', 'title'), ('dictionary', 'description')]
    assert found[0]['excerpt'].startswith('Restart') and found[2]['title'] == 'Shop: orders.total' and found[2]['element_id'] == 'e1'
    assert docs.search('zzzz', documents, models) == []
    for bad in ('', 'a', 'x' * 101):
        with pytest.raises(docs.DocumentRefused):
            docs.search(bad, documents, models)


class FakeProjects:
    """The two reads of the project asset service the document routes use."""

    def __init__(self, assets):
        self.assets = assets

    def project_state(self, uid, roles, project_id):
        return {'access': 'editor', 'assets': [{k: v for k, v in a.items() if k != 'content'} for a in self.assets]}

    def get_asset(self, uid, roles, project_id, asset_id, version=None):
        return next(a for a in self.assets if a['asset_id'] == asset_id)


def make_app(tmp_path, assets):
    app = Flask(__name__)
    app.secret_key = 'documents-test'
    app.config.update(TESTING=True, LOGIN_DISABLED=True, CDEADMIN_DESIGN_STORE_PATH=str(tmp_path / 'docs.fdb'))
    try:
        store = init_routes_app(app, FakeProjects(assets))
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    return app, store


def test_the_routes_preview_publish_and_search_over_the_real_design_store(tmp_path):
    assets = [{'asset_id': 'a1', 'asset_type': md.ASSET_TYPE, 'name': 'Runbook', 'path': 'runbook.md', 'content': {'format': md.FORMAT, 'text': '# Runbook\n\nSee [[model:Shop]] and [[model:Gone]].\n\nBilling goes first.'}},
              {'asset_id': 'a2', 'asset_type': 'cdeadmin.sql-notebook.v1', 'name': 'Not a document', 'path': 'n.sql', 'content': {}}]
    app, store = make_app(tmp_path, assets)
    made = import_erd_external(store, StoreDDNProcess(store), project_id='p1', actor_id=1, payload={'format': 'sql', 'title': 'Shop', 'sql': 'CREATE TABLE customers (id BIGINT PRIMARY KEY, email VARCHAR(80));'})
    design_id = made['design']['id']
    rows = dd.read_dictionary(store, design_id=design_id)['rows']
    email = next(r for r in rows if r['name'] == 'email')
    dd.save_entries(store, StoreDDNProcess(store), design_id=design_id, actor_id=1, entries={email['element_id']: {'description': 'Where billing mail goes.'}})
    client = app.test_client()
    base = '/cdeadmin/api/projects/p1/documents/'
    shown = client.post(base + 'preview', json={'text': 'Link [[model:Shop]] and [[dictionary:Shop/customers.email]] and [[document:Runbook]] and [[model:Gone]].'}).get_json()['data']
    assert shown['broken'] == ['model:Gone'] and shown['links']['dictionary:Shop/customers.email']['target']['element_id'] == email['element_id']
    assert shown['links']['document:Runbook']['target']['asset_id'] == 'a1'
    assert client.post(base + 'preview', json={'text': 5}).status_code == 400
    pdf = client.post(base + 'publish', json={'document_id': 'a1', 'format': 'pdf'}).get_json()['data']
    assert base64.b64decode(pdf['data_base64'])[:5] == b'%PDF-' and pdf['filename'] == 'Runbook.pdf'
    docx = client.post(base + 'publish', json={'design_id': design_id, 'format': 'docx'}).get_json()['data']
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(docx['data_base64']))) as z:
        assert 'Where billing mail goes.' in z.read('word/document.xml').decode('utf-8') and docx['filename'].startswith('data-dictionary-Shop')
    assert client.post(base + 'publish', json={'document_id': 'nope', 'format': 'pdf'}).status_code == 400
    assert client.post(base + 'publish', json={'document_id': 'a1', 'format': 'exe'}).status_code == 400
    found = client.post(base + 'search', json={'q': 'billing'}).get_json()['data']['results']
    assert {(f['kind'], f['title']) for f in found} == {('document', 'Runbook'), ('dictionary', 'Shop: customers.email')}
    assert client.post(base + 'search', json={'q': 'a'}).status_code == 400
    assert json.dumps(found)                                                                       # plain data

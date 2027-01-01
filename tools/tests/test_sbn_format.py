"""Files and designs saved before the notation was renamed still open, and everything written is in today's form."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'web'), str(ROOT / 'tools')]
from pgadmin.cdeadmin.bi_jobs import git_store                                        # noqa: E402
from pgadmin.cdeadmin.ddn_render import scene                                         # noqa: E402
from pgadmin.cdeadmin.design_store import ddn_elements                                # noqa: E402
from pgadmin.cdeadmin.design_store.service import DesignStore                         # noqa: E402
from pgadmin.cdeadmin.workspace import assets, design_conversion, sbn_format          # noqa: E402

CASES = json.loads((ROOT / 'web/regression/javascript/cdeadmin/fixtures/notation_rename.json').read_text())
OLD_CHART = CASES[0]['old']['files']['plan.ddn']


class ConverterTests(unittest.TestCase):
    def test_the_shared_cases(self):
        for case in CASES:
            with self.subTest(case['name']):
                self.assertEqual(sbn_format.upgrade_workspace(case['old']), case['new'])
                self.assertEqual(sbn_format.upgrade_workspace(case['new']), case['new'])

    def test_two_files_may_not_become_one(self):
        with self.assertRaisesRegex(ValueError, 'same name'):
            sbn_format.upgrade_files({'a.ddn': '', 'a.sbnd': ''})

    def test_the_drawing_is_the_same(self):
        new = scene.build_scene(CASES[0]['new']['files']['plan.sbnd'])
        self.assertEqual(scene.build_scene(sbn_format.upgrade(OLD_CHART))['items'], new['items'])

    def test_asset_with_a_baseline(self):
        old, new = CASES[0]['old'], CASES[0]['new']
        saved = assets._ddn_snapshot({**old, 'firebirdDesign': {'baseline': old}})
        self.assertEqual(saved, {**new, 'firebirdDesign': {'baseline': new}})
        row = mock.Mock(schema_name='cdeadmin.ddn-asset.v1', content=json.dumps({**old, 'firebirdDesign': {'baseline': old}}))
        self.assertEqual(assets._stored_content(row), saved)

    def test_merge_of_three_old_designs(self):
        old = CASES[0]['old']
        self.assertEqual(list(design_conversion.merge_design({'baseline': old, 'draft': old, 'incoming': old})['files']), ['plan.sbnd'])


class SavedDesignTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.store = DesignStore(self.root / 'designs.fdb')
        with mock.patch.object(ddn_elements, 'upgrade', lambda text: text):             # saved by an earlier Studio
            made = self.store.create_design(project_id='p', kind='erd', key='k', title='T', ddn_text=OLD_CHART, actor_id=1)
        self.design = made['id']

    def stored(self, version):
        conn = self.store._connect()
        try:
            return dict(conn.execute('SELECT ddn_text, ddn_sha256 FROM design_version WHERE design_id = ? AND version = ?', (self.design, version)).fetchone())
        finally:
            conn.close()

    def test_read_save_and_go_back(self):
        before = self.stored(1)
        self.assertIn('version ddn-next-1', before['ddn_text'])
        read = self.store.get_design(self.design)['version']
        self.assertTrue(read['ddn_text'].startswith('version sbnd_v1.00'))
        self.assertEqual(read['ddn_sha256'], ddn_elements.sha256_text(read['ddn_text']))
        self.assertEqual((read['stored_sha256'], read['dialect_version']), (before['ddn_sha256'], 'sbnd_v1.00'))
        self.store.save_version(self.design, expected_head_version=1, ddn_text=before['ddn_text'], actor_id=1)
        self.assertIn('version sbnd_v1.00', self.stored(2)['ddn_text'])
        self.assertEqual(self.stored(1), before)                                          # a saved version never changes

    def test_git_file_of_either_ending_is_not_reported_as_changed(self):
        repo = self.root / 'repo'
        repo.mkdir()
        self.store.link_git(self.design, repository='r', path='designs/one.ddn')
        target = repo / 'designs/one.ddn'
        target.parent.mkdir()
        target.write_text(self.stored(1)['ddn_text'], encoding='utf-8')
        self.assertEqual(self.store.check_git_drift(self.design, repo_root=repo)['sync_state'], 'synced')
        self.store.export_to_git(self.design, repo)
        self.assertTrue(target.read_text().startswith('version sbnd_v1.00'))
        self.assertEqual(self.store.check_git_drift(self.design, repo_root=repo)['sync_state'], 'synced')
        target.write_text(target.read_text() + '\n// edited\n', encoding='utf-8')
        self.assertEqual(self.store.check_git_drift(self.design, repo_root=repo)['sync_state'], 'out_of_sync')


class JobInGitTests(unittest.TestCase):
    def test_a_job_keeps_the_file_its_history_is_in(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'jobs').mkdir()
            settings = {'directory': 'jobs'}
            self.assertEqual(git_store.job_path(settings, 'job-00000001', folder), 'jobs/job-00000001.sbnd')
            (Path(folder) / 'jobs/job-00000001.ddn').write_text('')
            self.assertEqual(git_store.job_path(settings, 'job-00000001', folder), 'jobs/job-00000001.ddn')


if __name__ == '__main__':
    unittest.main()

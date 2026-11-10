# Unit tests for the run manifest recording of the run_pipeline operator.

import glob
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

# import the operators from the repository root, whatever the working directory
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from operators.base import runinfo
from operators.run_pipeline.operator import RunPipeline

REPO_PATH = Path(__file__).resolve().parent.parent.parent


class _RunPipelineHarness(unittest.TestCase):
    '''Sets a RunPipeline up as if framesense.py had loaded it over a test collections file'''

    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp())
        collections_path = self.test_dir / 'collections.json'
        collections_path.write_text('{}')

        self.operator = RunPipeline()
        self.operator.set_context({
            'framesense_folder_path': REPO_PATH,
            'collections': [
                {'id': 'test-col', 'attributes': {'path': self.test_dir / 'videos'}}
            ],
            'collections_meta': {},
            'collections_path': collections_path,
            'command_args': SimpleNamespace(filter='v139', exclude='', skip=True, verbose=False, redo=False, serve=None),
            'debug': False
        })
        self.operator.params = {
            'pipeline': 'default',
            'stop_before': '',
            'run_manifest_path': ''
        }

    def _simulate_successful_run(self):
        self.operator._begin_run('default')
        self.operator._start_operation_record('clip_full_video', {'params': {}, 'exclude': '-sub'})
        self.operator._end_operation_record(45.2)
        self.operator._start_operation_record('extract_sound_ffmpeg', {'params': {}, 'exclude': ''})
        self.operator._end_operation_record(192.4)
        self.operator._end_run()
        self.operator._write_run_manifest()

    def _latest_manifest(self):
        manifests = glob.glob(str(self.test_dir / '_runs' / 'default-*.json'))
        self.assertEqual(len(manifests), 1)
        return json.loads(Path(manifests[0]).read_text())


class WriteRunManifestTestCase(_RunPipelineHarness):
    '''_write_run_manifest: what was run, when, on what hardware, and how long it took'''

    def test_writes_the_manifest_under_runs_next_to_the_collections_file(self):
        self._simulate_successful_run()
        manifest = self._latest_manifest()

        self.assertEqual(manifest['pipeline'], 'default')
        self.assertEqual(manifest['status'], 'completed')
        self.assertRegex(manifest['started_at'], r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$')
        self.assertGreaterEqual(manifest['duration_seconds'], 0)
        self.assertEqual(manifest['filter'], 'v139')
        self.assertTrue(manifest['skip'])
        self.assertEqual(manifest['collections'], [
            {'id': 'test-col', 'path': str(self.test_dir / 'videos')}
        ])

    def test_records_the_operations_with_their_measured_durations(self):
        self._simulate_successful_run()
        manifest = self._latest_manifest()

        self.assertEqual(len(manifest['operations']), 2)
        first, second = manifest['operations']
        self.assertEqual(first['operator'], 'clip_full_video')
        self.assertEqual(first['status'], 'completed')
        self.assertAlmostEqual(first['duration_seconds'], 45.2, places=2)
        self.assertEqual(first['exclude'], '-sub')
        self.assertEqual(second['operator'], 'extract_sound_ffmpeg')
        self.assertAlmostEqual(second['duration_seconds'], 192.4, places=2)
        self.assertLessEqual(first['started_at'], second['started_at'])

    def test_records_the_environment(self):
        self._simulate_successful_run()
        manifest = self._latest_manifest()

        self.assertEqual(set(manifest.keys()), {
            'pipeline', 'status', 'started_at', 'finished_at', 'duration_seconds',
            'filter', 'exclude', 'skip', 'collections',
            'framesense', 'host', 'gpu', 'slurm', 'operations'
        })
        self.assertEqual(set(manifest['framesense'].keys()), {'version', 'git_hash'})
        self.assertEqual(manifest['framesense']['git_hash'],
                         runinfo.get_git_hash(REPO_PATH))
        self.assertEqual(set(manifest['host'].keys()), {'hostname', 'platform', 'python'})

    def test_a_failed_run_is_recorded_as_failed(self):
        self.operator._begin_run('default')
        self.operator._start_operation_record('clip_full_video', {'params': {}, 'exclude': ''})
        # no _end_operation_record, no _end_run: the run stopped mid-operation
        self.operator._write_run_manifest()

        manifest = self._latest_manifest()
        self.assertEqual(manifest['status'], 'failed')
        self.assertEqual(manifest['operations'][0]['status'], 'running')
        self.assertIsNone(manifest['operations'][0]['duration_seconds'])


class RunManifestPathTestCase(_RunPipelineHarness):
    '''_get_run_manifest_path: the default location and the run_manifest_path parameter'''

    def test_default_path_under_runs(self):
        self.operator._begin_run('default')
        manifest_path = self.operator._get_run_manifest_path()
        self.assertEqual(manifest_path.parent, self.test_dir / '_runs')
        self.assertRegex(manifest_path.name, r'^default-\d{8}T\d{6}Z\.json$')

    def test_custom_path_is_relative_to_the_collections_file(self):
        self.operator.params['run_manifest_path'] = 'my-runs/run.json'
        self.operator._begin_run('default')
        self.assertEqual(self.operator._get_run_manifest_path(), self.test_dir / 'my-runs' / 'run.json')

    def test_writes_to_the_custom_path(self):
        self.operator.params['run_manifest_path'] = 'my-run.json'
        self._simulate_successful_run()
        self.assertTrue((self.test_dir / 'my-run.json').is_file())


class NoRunStateTestCase(_RunPipelineHarness):
    '''_write_run_manifest: does nothing when the run was never started (e.g. a validation error)'''

    def test_no_manifest_is_written(self):
        self.operator._write_run_manifest()
        self.assertFalse((self.test_dir / '_runs').exists())


if __name__ == '__main__':
    unittest.main()

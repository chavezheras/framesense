# Unit tests for the make_pipeline_diagram operator:
# validation of the diagram definition and selection of the run manifest.

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

# import the operators from the repository root, whatever the working directory
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from operators.make_pipeline_diagram.operator import MakePipelineDiagram

REPO_PATH = Path(__file__).resolve().parent.parent.parent


class _MakePipelineDiagramHarness(unittest.TestCase):
    '''Sets a MakePipelineDiagram up as if framesense.py had loaded it over a test collections file'''

    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp())
        collections_path = self.test_dir / 'collections.json'
        collections_path.write_text('{}')

        self.operator = MakePipelineDiagram()
        self.operator.set_context({
            'framesense_folder_path': REPO_PATH,
            'collections': [],
            'collections_meta': {},
            'collections_path': collections_path,
            'command_args': SimpleNamespace(filter='', exclude='', verbose=False, redo=False, skip=False, serve=None),
            'debug': False
        })
        self.operator.params = {'pipeline': 'default', 'version': '', 'manifest': '', 'output': ''}

    def _write_manifest(self, file_name, content):
        runs_dir = self.test_dir / '_runs'
        runs_dir.mkdir(exist_ok=True)
        manifest_path = runs_dir / file_name
        manifest_path.write_text(json.dumps(content))
        return manifest_path


class DiagramValidationTestCase(_MakePipelineDiagramHarness):
    '''_check_diagram: the shape of the diagram definition of a pipeline'''

    def _valid_diagram(self):
        return {
            'nodes': [
                {'id': 'a', 'label': 'A'},
                {'id': 'b', 'label': 'B'}
            ],
            'edges': [['a', 'b']]
        }

    def test_a_valid_diagram_passes(self):
        self.operator._check_diagram('default', self._valid_diagram())

    def test_a_diagram_without_edges_passes(self):
        self.operator._check_diagram('default', {'nodes': [{'id': 'a', 'label': 'A'}]})

    def test_not_an_object_fails(self):
        with self.assertRaises(SystemExit):
            self.operator._check_diagram('default', ['a'])

    def test_empty_nodes_fails(self):
        with self.assertRaises(SystemExit):
            self.operator._check_diagram('default', {'nodes': []})

    def test_a_node_without_id_fails(self):
        with self.assertRaises(SystemExit):
            self.operator._check_diagram('default', {'nodes': [{'label': 'A'}]})

    def test_a_node_with_an_invalid_id_fails(self):
        with self.assertRaises(SystemExit):
            self.operator._check_diagram('default', {'nodes': [{'id': 'a b'}]})

    def test_a_duplicate_node_id_fails(self):
        with self.assertRaises(SystemExit):
            self.operator._check_diagram('default', {'nodes': [{'id': 'a'}, {'id': 'a'}]})

    def test_an_edge_referencing_an_unknown_node_fails(self):
        with self.assertRaises(SystemExit):
            self.operator._check_diagram('default', {'nodes': [{'id': 'a'}], 'edges': [['a', 'c']]})

    def test_an_edge_with_more_than_two_nodes_fails(self):
        with self.assertRaises(SystemExit):
            self.operator._check_diagram('default', {'nodes': [{'id': 'a'}], 'edges': [['a', 'a', 'a']]})

    def test_a_node_with_a_link_passes(self):
        diagram_def = self._valid_diagram()
        diagram_def['nodes'][0]['link'] = 'data_audit.html'
        self.operator._check_diagram('default', diagram_def)

    def test_a_node_with_a_non_string_link_fails(self):
        diagram_def = self._valid_diagram()
        diagram_def['nodes'][0]['link'] = 42
        with self.assertRaises(SystemExit):
            self.operator._check_diagram('default', diagram_def)

    def test_a_node_with_a_link_and_a_link_label_passes(self):
        diagram_def = self._valid_diagram()
        diagram_def['nodes'][0]['link'] = 'data_audit.html'
        diagram_def['nodes'][0]['link_label'] = 'data audit'
        self.operator._check_diagram('default', diagram_def)

    def test_a_node_with_a_non_string_link_label_fails(self):
        diagram_def = self._valid_diagram()
        diagram_def['nodes'][0]['link_label'] = 42
        with self.assertRaises(SystemExit):
            self.operator._check_diagram('default', diagram_def)

    def test_a_diagram_with_a_watch_time_passes(self):
        diagram_def = self._valid_diagram()
        diagram_def['watch_time_hours'] = 144
        self.operator._check_diagram('default', diagram_def)

    def test_a_non_numeric_watch_time_fails(self):
        diagram_def = self._valid_diagram()
        diagram_def['watch_time_hours'] = '144h'
        with self.assertRaises(SystemExit):
            self.operator._check_diagram('default', diagram_def)

    def test_a_non_positive_watch_time_fails(self):
        for watch_time in [0, -1]:
            diagram_def = self._valid_diagram()
            diagram_def['watch_time_hours'] = watch_time
            with self.assertRaises(SystemExit):
                self.operator._check_diagram('default', diagram_def)


class ManifestSelectionTestCase(_MakePipelineDiagramHarness):
    '''_load_manifest: the latest run manifest of the pipeline, or the manifest parameter'''

    def test_none_without_a_runs_dir(self):
        self.assertIsNone(self.operator._load_manifest('default'))

    def test_none_when_only_other_pipelines_ran(self):
        self._write_manifest('other-20261103T091402Z.json', {'pipeline': 'other'})
        self.assertIsNone(self.operator._load_manifest('default'))

    def test_the_latest_manifest_of_the_pipeline_is_selected(self):
        older = self._write_manifest('default-20261101T091402Z.json', {'started_at': '2026-11-01T09:14:02Z'})
        newer = self._write_manifest('default-20261103T091402Z.json', {'started_at': '2026-11-03T09:14:02Z'})
        manifest = self.operator._load_manifest('default')
        self.assertEqual(manifest['started_at'], '2026-11-03T09:14:02Z')

    def test_the_manifest_parameter_is_used_when_set(self):
        self._write_manifest('default-20261103T091402Z.json', {'started_at': '2026-11-03T09:14:02Z'})
        custom = self._write_manifest('my-run.json', {'started_at': '2026-10-01T00:00:00Z'})
        self.operator.params['manifest'] = str(custom)
        manifest = self.operator._load_manifest('default')
        self.assertEqual(manifest['started_at'], '2026-10-01T00:00:00Z')

    def test_a_missing_manifest_parameter_fails(self):
        self.operator.params['manifest'] = 'nope.json'
        with self.assertRaises(SystemExit):
            self.operator._load_manifest('default')


class OutputPathTestCase(_MakePipelineDiagramHarness):
    '''_get_output_path: the default location and the output parameter'''

    def test_default_path_next_to_the_collections_file(self):
        self.assertEqual(self.operator._get_output_path('default'), self.test_dir / 'pipeline-default.mmd')

    def test_version_in_the_default_path(self):
        self.operator.params['version'] = 'v5'
        self.assertEqual(self.operator._get_output_path('default'), self.test_dir / 'pipeline-default-v5.mmd')

    def test_custom_path_is_relative_to_the_collections_file(self):
        self.operator.params['output'] = 'diagrams/p.mmd'
        self.assertEqual(self.operator._get_output_path('default'), self.test_dir / 'diagrams' / 'p.mmd')


if __name__ == '__main__':
    unittest.main()

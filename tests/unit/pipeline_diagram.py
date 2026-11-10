# Unit tests for the pipeline diagram helpers of the base operator (operators/base/diagram.py).

import sys
import unittest
from pathlib import Path

# import the base helpers from the repository root, whatever the working directory
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from operators.base import diagram

OPERATIONS = [
    {'operator': 'clip_full_video', 'params': {}},
    {'operator': 'extract_sound_ffmpeg', 'params': {}},
    {'operator': 'answer_separators_vlm', 'params': {'model': 'RedHatAI/Qwen3.8-27B-INT4'}}
]

MANIFEST = {
    'pipeline': 'default',
    'status': 'completed',
    'started_at': '2026-07-09T12:00:00Z',
    'host': {'hostname': 'create-gpu-01'},
    'gpu': 'NVIDIA L40S',
    'operations': [
        {'operator': 'clip_full_video', 'duration_seconds': 45},
        {'operator': 'extract_sound_ffmpeg', 'duration_seconds': 192},
        {'operator': 'answer_separators_vlm', 'duration_seconds': 3724}
    ]
}

# the check symbols, as drawn in the labels and the key
GREEN_DIAMOND = "<span style='color:#2E7D32'>\u25c6</span>"
AMBER_DIAMOND = "<span style='color:#FF8F00'>\u25c6</span>"
GREY_DIAMOND = "<span style='color:#757575'>\u25c6</span>"


class FormatDurationTestCase(unittest.TestCase):
    '''format_duration: short human readable durations'''

    def test_seconds_only(self):
        self.assertEqual(diagram.format_duration(45), '45s')

    def test_minutes_and_seconds(self):
        self.assertEqual(diagram.format_duration(192), '3m 12s')

    def test_hours_and_minutes(self):
        self.assertEqual(diagram.format_duration(3724), '1h 2m')

    def test_zero(self):
        self.assertEqual(diagram.format_duration(0), '0s')

    def test_none_and_invalid(self):
        self.assertEqual(diagram.format_duration(None), '')
        self.assertEqual(diagram.format_duration('nope'), '')


class CheckSymbolTestCase(unittest.TestCase):
    '''check_symbol and duration_line: the symbols of the checks and the line of a duration'''

    def test_symbols_of_the_known_and_other_checks(self):
        self.assertEqual(diagram.check_symbol('Auto check'), GREEN_DIAMOND)
        self.assertEqual(diagram.check_symbol('manual CHECK'), AMBER_DIAMOND)
        self.assertEqual(diagram.check_symbol('Bad during silence'), GREY_DIAMOND)

    def test_the_duration_is_bold_with_a_clock(self):
        self.assertEqual(diagram.duration_line(45), '<b>\u23f1 45s</b>')
        self.assertEqual(diagram.duration_line(172800), '<b>\u23f1 48h 0m</b>')
        self.assertEqual(diagram.duration_line(None), '')


class OperatorAndModelUrlTestCase(unittest.TestCase):
    '''operator_url and model_url: the links to the operator cards and the model cards'''

    def test_the_url_of_an_operator(self):
        self.assertEqual(diagram.operator_url('detect_speech_vad'),
                         'https://github.com/kingsdigitallab/framesense/tree/main/operators/detect_speech_vad/')

    def test_the_url_of_a_hugging_face_model(self):
        self.assertEqual(diagram.model_url('nvidia/canary-1b-v2'), 'https://huggingface.co/nvidia/canary-1b-v2')
        self.assertEqual(diagram.model_url('RedHatAI/Qwen3.8-27B-INT4'), 'https://huggingface.co/RedHatAI/Qwen3.8-27B-INT4')

    def test_no_url_for_models_without_an_org(self):
        self.assertEqual(diagram.model_url('qwen2.5-vl-72b'), '')
        self.assertEqual(diagram.model_url(''), '')


class BuildMermaidTestCase(unittest.TestCase):
    '''build_mermaid: the flowchart structure, the annotations, the run data and the links'''

    def test_the_init_directive_and_the_layout(self):
        mermaid = diagram.build_mermaid('default', OPERATIONS)
        self.assertEqual(mermaid.splitlines()[0], diagram.INIT_DIRECTIVE)
        self.assertEqual(mermaid.splitlines()[1], 'flowchart LR')

    def test_structure_without_a_manifest(self):
        mermaid = diagram.build_mermaid('default', OPERATIONS)
        self.assertIn('pipeline "default"', mermaid)
        self.assertIn('op0["clip_full_video"]', mermaid)
        self.assertIn('op1["extract_sound_ffmpeg"]', mermaid)
        self.assertIn('op0 --> op1', mermaid)
        self.assertIn('op1 --> op2', mermaid)
        # no duration, no run context, without a manifest
        self.assertNotIn('45s', mermaid)
        self.assertNotIn('%% run', mermaid)

    def test_model_of_the_params_is_linked_to_its_model_card(self):
        mermaid = diagram.build_mermaid('default', OPERATIONS)
        self.assertIn("op2[\"answer_separators_vlm<br/>"
                      "<a href='https://huggingface.co/RedHatAI/Qwen3.8-27B-INT4'>RedHatAI/Qwen3.8-27B-INT4</a>\"]", mermaid)

    def test_durations_of_the_manifest_are_shown_in_the_nodes(self):
        # the durations are bold with a clock, so they stand out from the text
        mermaid = diagram.build_mermaid('default', OPERATIONS, MANIFEST)
        self.assertIn('clip_full_video<br/><b>\u23f1 45s</b>', mermaid)
        self.assertIn('extract_sound_ffmpeg<br/><b>\u23f1 3m 12s</b>', mermaid)
        self.assertIn('answer_separators_vlm<br/>'
                      "<a href='https://huggingface.co/RedHatAI/Qwen3.8-27B-INT4'>RedHatAI/Qwen3.8-27B-INT4</a>"
                      '<br/><b>\u23f1 1h 2m</b>', mermaid)

    def test_the_nodes_link_to_their_operator_cards(self):
        mermaid = diagram.build_mermaid('default', OPERATIONS)
        self.assertIn('click op0 "https://github.com/kingsdigitallab/framesense/tree/main/operators/clip_full_video/"', mermaid)
        self.assertIn('click op2 "https://github.com/kingsdigitallab/framesense/tree/main/operators/answer_separators_vlm/"', mermaid)

    def test_run_context_and_status_in_the_header(self):
        mermaid = diagram.build_mermaid('default', OPERATIONS, MANIFEST, version='v5')
        self.assertIn('%% pipeline "default" v5 - completed', mermaid)
        self.assertIn('%% run 2026-07-09T12:00:00Z on create-gpu-01 (NVIDIA L40S)', mermaid)

    def test_operations_not_in_the_manifest_have_no_duration(self):
        manifest = {'operations': [{'operator': 'clip_full_video', 'duration_seconds': 45}]}
        mermaid = diagram.build_mermaid('default', OPERATIONS, manifest)
        self.assertIn('clip_full_video<br/><b>\u23f1 45s</b>', mermaid)
        self.assertIn('op1["extract_sound_ffmpeg"]', mermaid)

    def test_failed_operation_with_no_duration_is_not_annotated(self):
        manifest = {'operations': [{'operator': 'clip_full_video', 'duration_seconds': None}]}
        mermaid = diagram.build_mermaid('default', OPERATIONS, manifest)
        self.assertIn('op0["clip_full_video"]', mermaid)

    def test_quotes_in_names_are_escaped(self):
        operations = [{'operator': 'a"b'}]
        mermaid = diagram.build_mermaid('default', operations)
        self.assertIn("op0[\"a'b\"]", mermaid)

    def test_empty_pipeline(self):
        mermaid = diagram.build_mermaid('default', [])
        self.assertEqual(mermaid.splitlines(),
                         [diagram.INIT_DIRECTIVE, 'flowchart LR', '    %% pipeline "default"'])


BRANCHED_DIAGRAM = {
    'title': 'ISSA pipeline',
    'watch_time_hours': 144,
    'nodes': [
        {'id': 'input', 'label': 'Input video collection(s)', 'link': 'data_audit.html', 'link_label': 'data audit'},
        {'id': 'compress', 'label': 'Compress videos', 'operator': 'transcode_clips_ffmpeg'},
        {'id': 'arrange', 'label': 'Re-arrange into folders', 'operator': 'clip_full_video'},
        {'id': 'extract', 'label': 'Extract audio channel', 'operator': 'extract_sound_ffmpeg', 'branch': 'Transcription'},
        {'id': 'vad', 'label': 'Active Voice Detection', 'operator': 'detect_speech_vad', 'branch': 'Transcription'},
        {'id': 'transcribe', 'label': 'Transcribe', 'operator': 'transcribe_vad_parakeet', 'branch': 'Transcription'},
        {'id': 'subtitle', 'label': 'Generate subtitle file', 'operator': 'transcription_vad_sub',
         'branch': 'Transcription', 'checks': ['Manual check']},
        {'id': 'overlay', 'label': 'Overlay subs on video', 'operator': 'sub_clips_ffmpeg',
         'branch': 'Transcription', 'checks': ['Manual check']},
        {'id': 'boundaries', 'label': 'Detect programme boundaries', 'operator': 'answer_separators_vlm',
         'branch': 'Visual segmentation', 'checks': ['Auto check', 'Manual check']},
        {'id': 'split', 'label': 'Split video into programmes', 'operator': 'separate_clips_ffmpeg', 'branch': 'Visual segmentation'},
        {'id': 'vqa', 'label': 'VQA for content description', 'operator': 'answer_clips_vlm'},
        {'id': 'segments', 'label': 'Inner segments', 'checks': ['Manual check']},
        {'id': 'metadata', 'label': 'Descriptive metadata', 'checks': ['Manual check']}
    ],
    'edges': [
        ['input', 'compress'],
        ['compress', 'arrange'],
        ['arrange', 'extract'],
        ['arrange', 'boundaries'],
        ['extract', 'vad'],
        ['vad', 'transcribe'],
        ['transcribe', 'subtitle'],
        ['subtitle', 'overlay'],
        ['boundaries', 'split'],
        ['overlay', 'split'],
        ['split', 'vqa'],
        ['vqa', 'metadata'],
        ['vqa', 'segments']
    ]
}

BRANCHED_OPERATIONS = [
    {'operator': 'transcode_clips_ffmpeg', 'params': {}},
    {'operator': 'extract_sound_ffmpeg', 'params': {}},
    {'operator': 'detect_speech_vad', 'params': {}},
    {'operator': 'transcribe_vad_parakeet', 'params': {'model': 'nvidia/canary-1b-v2'}},
    {'operator': 'answer_separators_vlm', 'params': {'model': 'RedHatAI/Qwen3.8-27B-INT4'}},
    {'operator': 'answer_clips_vlm', 'params': {'model': 'RedHatAI/Qwen3.8-27B-INT4'}},
    {'operator': 'answer_clips_vlm', 'params': {'model': 'RedHatAI/Qwen3.8-27B-INT4'}}
]

BRANCHED_MANIFEST = {
    'status': 'completed',
    'duration_seconds': 172800,
    'started_at': '2026-11-03T09:14:02Z',
    'host': {'hostname': 'create-gpu-03'},
    'gpu': 'NVIDIA L40S',
    'operations': [
        {'operator': 'transcode_clips_ffmpeg', 'duration_seconds': 3000},
        {'operator': 'extract_sound_ffmpeg', 'duration_seconds': 3300},
        {'operator': 'detect_speech_vad', 'duration_seconds': 14400},
        {'operator': 'answer_clips_vlm', 'duration_seconds': 50000},
        {'operator': 'answer_clips_vlm', 'duration_seconds': 30000}
    ]
}


class IsValidNodeIdTestCase(unittest.TestCase):
    '''is_valid_node_id: mermaid safe node ids'''

    def test_valid_ids(self):
        for node_id in ['compress', 'vad', 'split-1', 'vqa_2', 'A']:
            self.assertTrue(diagram.is_valid_node_id(node_id))

    def test_invalid_ids(self):
        for node_id in ['', '1abc', 'a b', 'a.b', 'branch1', 'a"b']:
            self.assertFalse(diagram.is_valid_node_id(node_id))


class BuildMermaidFromDiagramTestCase(unittest.TestCase):
    '''build_mermaid_from_diagram: the branched layout (top to bottom, a caption,
    titled branches, checks as diamonds, the operator and model links, a key)'''

    def test_the_init_directive_and_the_layout(self):
        mermaid = diagram.build_mermaid_from_diagram('default', BRANCHED_DIAGRAM)
        self.assertEqual(mermaid.splitlines()[0], diagram.INIT_DIRECTIVE)
        self.assertEqual(mermaid.splitlines()[1], 'flowchart TB')

    def test_the_input_node_feeds_the_compression(self):
        mermaid = diagram.build_mermaid_from_diagram('default', BRANCHED_DIAGRAM)
        # the label is plain, the link is a separate line below it (its link_label)
        self.assertIn("input[\"Input video collection(s)<br/><a href='data_audit.html'>data audit</a>\"]", mermaid)
        self.assertIn('    input --> compress', mermaid)
        # the input is not an operator: no model, no duration, no click
        self.assertNotIn('click input', mermaid)

    def test_a_node_link_is_a_line_below_the_label(self):
        # a node with a link keeps its label plain and shows a line below it,
        # its link_label (or "link"), linked to its url
        diagram_def = {'nodes': [{'id': 'a', 'label': 'A'}, {'id': 'b', 'label': 'B', 'link': 'https://example.com'}],
                       'edges': [['a', 'b']]}
        mermaid = diagram.build_mermaid_from_diagram('default', diagram_def)
        self.assertIn('a["A"]', mermaid)
        self.assertIn("b[\"B<br/><a href='https://example.com'>link</a>\"]", mermaid)

    def test_branches_are_subgraphs_with_their_nodes(self):
        mermaid = diagram.build_mermaid_from_diagram('default', BRANCHED_DIAGRAM)
        self.assertIn('subgraph branch1["Transcription"]', mermaid)
        self.assertIn('subgraph branch2["Visual segmentation"]', mermaid)
        transcription = mermaid.split('subgraph branch1["Transcription"]')[1].split('end')[0]
        self.assertIn('extract["Extract audio channel"]', transcription)
        self.assertIn('overlay["Overlay subs on video', transcription)
        self.assertNotIn('boundaries', transcription)
        visual = mermaid.split('subgraph branch2["Visual segmentation"]')[1].split('end')[0]
        self.assertIn('boundaries["Detect programme boundaries', visual)
        self.assertIn('split["Split video into programmes"]', visual)

    def test_the_branches_merge_at_the_split_step(self):
        mermaid = diagram.build_mermaid_from_diagram('default', BRANCHED_DIAGRAM)
        self.assertIn('    overlay --> split', mermaid)
        self.assertIn('    boundaries --> split', mermaid)
        self.assertIn('    split --> vqa', mermaid)
        self.assertNotIn('    overlay --> vqa', mermaid)

    def test_the_title_is_a_caption_with_the_run_context(self):
        mermaid = diagram.build_mermaid_from_diagram('default', BRANCHED_DIAGRAM)
        self.assertIn('title["<b>ISSA pipeline</b>"]', mermaid)
        self.assertIn('classDef title fill:#263238,stroke:#263238,color:#ECEFF1', mermaid)
        self.assertIn('class title title', mermaid)
        # tied to the first node of the diagram with an invisible link
        self.assertIn('title ~~~ input', mermaid)

    def test_the_version_and_the_run_are_appended_to_the_title(self):
        mermaid = diagram.build_mermaid_from_diagram('default', BRANCHED_DIAGRAM, BRANCHED_OPERATIONS, BRANCHED_MANIFEST, version='v5')
        self.assertIn('title["<b>ISSA pipeline v5</b><br/>run 2026-11-03T09:14:02Z on create-gpu-03 (NVIDIA L40S)"]', mermaid)

    def test_no_title_node_when_a_node_is_named_title(self):
        diagram_def = {'title': 'P', 'nodes': [{'id': 'title', 'label': 'T'}], 'edges': []}
        mermaid = diagram.build_mermaid_from_diagram('default', diagram_def)
        self.assertNotIn('classDef title', mermaid)

    def test_model_of_the_operator_is_linked_to_its_model_card(self):
        mermaid = diagram.build_mermaid_from_diagram('default', BRANCHED_DIAGRAM, BRANCHED_OPERATIONS)
        self.assertIn("transcribe[\"Transcribe<br/>"
                      "<a href='https://huggingface.co/nvidia/canary-1b-v2'>nvidia/canary-1b-v2</a>\"]", mermaid)
        self.assertIn("boundaries[\"Detect programme boundaries " + GREEN_DIAMOND + ' ' + AMBER_DIAMOND + '<br/>'
                      "<a href='https://huggingface.co/RedHatAI/Qwen3.8-27B-INT4'>RedHatAI/Qwen3.8-27B-INT4</a>\"]", mermaid)

    def test_durations_of_the_manifest_are_shown_in_the_nodes(self):
        mermaid = diagram.build_mermaid_from_diagram('default', BRANCHED_DIAGRAM, BRANCHED_OPERATIONS, BRANCHED_MANIFEST)
        self.assertIn('compress["Compress videos<br/><b>\u23f1 50m 0s</b>"]', mermaid)
        self.assertIn('extract["Extract audio channel<br/><b>\u23f1 55m 0s</b>"]', mermaid)
        self.assertIn('vad["Active Voice Detection<br/><b>\u23f1 4h 0m</b>"]', mermaid)

    def test_durations_of_an_operator_running_several_times_are_added(self):
        # answer_clips_vlm runs twice in the run (two passes): 50000 + 30000 s
        mermaid = diagram.build_mermaid_from_diagram('default', BRANCHED_DIAGRAM, BRANCHED_OPERATIONS, BRANCHED_MANIFEST)
        self.assertIn('<b>\u23f1 22h 13m</b>', mermaid)

    def test_nodes_link_to_their_operator_cards(self):
        mermaid = diagram.build_mermaid_from_diagram('default', BRANCHED_DIAGRAM)
        self.assertIn('click compress "https://github.com/kingsdigitallab/framesense/tree/main/operators/transcode_clips_ffmpeg/"', mermaid)
        self.assertIn('click vad "https://github.com/kingsdigitallab/framesense/tree/main/operators/detect_speech_vad/"', mermaid)

    def test_run_context_and_version_in_the_header(self):
        mermaid = diagram.build_mermaid_from_diagram('default', BRANCHED_DIAGRAM, BRANCHED_OPERATIONS, BRANCHED_MANIFEST, version='v5')
        self.assertIn('%% pipeline "default" v5 - completed', mermaid)
        self.assertIn('%% run 2026-11-03T09:14:02Z on create-gpu-03 (NVIDIA L40S)', mermaid)

    def test_no_duration_without_a_manifest(self):
        mermaid = diagram.build_mermaid_from_diagram('default', BRANCHED_DIAGRAM, BRANCHED_OPERATIONS)
        self.assertNotIn('55m 0s', mermaid)
        self.assertNotIn('%% run', mermaid)

    def test_checks_are_drawn_as_diamonds_in_the_node(self):
        mermaid = diagram.build_mermaid_from_diagram('default', BRANCHED_DIAGRAM)
        self.assertIn('subtitle["Generate subtitle file ' + AMBER_DIAMOND + '"]', mermaid)
        self.assertIn('boundaries["Detect programme boundaries ' + GREEN_DIAMOND + ' ' + AMBER_DIAMOND + '"]', mermaid)
        # no side notes anymore
        self.assertNotIn('_check', mermaid)
        self.assertNotIn('-.->', mermaid)

    def test_the_key_lists_the_symbols_of_the_checks(self):
        mermaid = diagram.build_mermaid_from_diagram('default', BRANCHED_DIAGRAM)
        self.assertIn('classDef key fill:#ECEFF1,stroke:#90A4AE', mermaid)
        # legend order = first-appearance order of the checks across the nodes
        self.assertIn(AMBER_DIAMOND + ' Manual check<br/>' + GREEN_DIAMOND + ' Auto check', mermaid)
        self.assertIn('class legend key', mermaid)

    def test_the_key_is_tied_to_a_terminal_node_with_an_invisible_link(self):
        # the first terminal node in definition order is segments
        mermaid = diagram.build_mermaid_from_diagram('default', BRANCHED_DIAGRAM)
        self.assertIn('segments ~~~ legend', mermaid)

    def test_total_elapsed_and_realtime_ratio_in_the_key(self):
        # 144h of watch time over a run of 48h (172800s): 3.0x realtime
        mermaid = diagram.build_mermaid_from_diagram('default', BRANCHED_DIAGRAM, BRANCHED_OPERATIONS, BRANCHED_MANIFEST)
        self.assertIn('\u23f1 total elapsed: 48h 0m - 3.0\u00d7 realtime (144h of content)', mermaid)

    def test_no_realtime_ratio_without_a_watch_time(self):
        diagram_def = {key: value for key, value in BRANCHED_DIAGRAM.items() if key != 'watch_time_hours'}
        mermaid = diagram.build_mermaid_from_diagram('default', diagram_def, BRANCHED_OPERATIONS, BRANCHED_MANIFEST)
        self.assertIn('\u23f1 total elapsed: 48h 0m', mermaid)
        self.assertNotIn('realtime', mermaid)

    def test_no_key_without_checks_or_a_manifest(self):
        diagram_def = {'nodes': [{'id': 'a', 'label': 'A'}, {'id': 'b', 'label': 'B'}], 'edges': [['a', 'b']]}
        mermaid = diagram.build_mermaid_from_diagram('default', diagram_def)
        self.assertNotIn('legend', mermaid)


if __name__ == '__main__':
    unittest.main()

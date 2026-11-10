"""
Pipeline diagram helpers for FrameSense.

Pure functions turning a pipeline definition (from the collections file)
and, when available, the run manifest of an actual run (from run_pipeline),
into a mermaid flowchart. Used by the make_pipeline_diagram operator.

Two layouts are available:
* build_mermaid: the plain sequence of the operations of a pipeline
* build_mermaid_from_diagram: a branched diagram (top to bottom) declared
  under the diagram property of a pipeline, with a title, titled branches,
  checks drawn as symbols, and a key recording the checks,
  the total elapsed and the real-time ratio of the run

The generated diagrams carry a securityLevel: loose init directive so that,
when rendered with mermaid.js, the check symbols keep their colors and the
links to the operator cards and the model cards work. Renderers that force
a strict security level (e.g. GitHub) drop the links and the colors,
but keep the plain text.
"""

import re

NODE_ID_PATTERN = re.compile(r'^[A-Za-z][A-Za-z0-9_-]*$')

# where the operators of the repository live, the click target of a node
FRAMESENSE_OPERATORS_URL = 'https://github.com/kingsdigitallab/framesense/tree/main/operators'

# the symbols of the checks: a green diamond for the auto checks,
# an amber diamond for the manual ones, a grey diamond for the others.
# Single quotes are used so that the symbols stay safe inside a quoted label.
CHECK_SYMBOLS = {
    'auto check': "<span style='color:#2E7D32'>\u25c6</span>",
    'manual check': "<span style='color:#FF8F00'>\u25c6</span>"
}
OTHER_CHECK_SYMBOL = "<span style='color:#757575'>\u25c6</span>"

INIT_DIRECTIVE = "%%{init: {'securityLevel': 'loose'}}%%"


def format_duration(seconds):
    '''Formats a duration in seconds as a short human readable string ("1h 4m", "3m 12s", "45s")'''
    if not isinstance(seconds, (int, float)):
        return ''
    total = int(round(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f'{hours}h {minutes}m'
    if minutes:
        return f'{minutes}m {seconds}s'
    return f'{seconds}s'


def check_symbol(check):
    '''The symbol of a check: a green diamond for the auto checks,
    an amber diamond for the manual ones, a grey diamond for the others'''
    return CHECK_SYMBOLS.get(str(check).lower(), OTHER_CHECK_SYMBOL)


def duration_line(seconds):
    '''A duration as a bold line with a clock, so it stands out from the text of the node,
    an empty string when there is no duration'''
    duration = format_duration(seconds)
    return f'<b>\u23f1 {duration}</b>' if duration else ''


def operator_url(operator_name):
    '''The url of the operator card (the README of the operator folder)'''
    return f'{FRAMESENSE_OPERATORS_URL}/{operator_name}/'


def model_url(model):
    '''The url of the model card (hugging face) when the model looks like
    a hugging face identifier (org/name), an empty string otherwise'''
    if model and re.match(r'^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$', model):
        return f'https://huggingface.co/{model}'
    return ''


def is_valid_node_id(node_id):
    '''Returns True when the string can be used as an id of a mermaid node'''
    return bool(NODE_ID_PATTERN.match(node_id or '')) and not re.match(r'^branch\d+$', node_id)


def _escape(label):
    '''Makes a string safe to use inside a quoted mermaid node label'''
    return str(label).replace('"', "'")


def _run_context(manifest):
    '''Returns the context lines of a run (date, host, gpu) as a single line,
    an empty string without a manifest'''
    if not manifest:
        return ''
    started_at = manifest.get('started_at', '')
    hostname = manifest.get('host', {}).get('hostname', '')
    gpu = manifest.get('gpu') or 'no gpu'
    return f'run {started_at} on {hostname} ({gpu})'


def _header(pipeline_name, manifest, version):
    '''Returns the comment lines recording the pipeline name,
    the version and, when a manifest is given, the status and the run context'''
    header = f'pipeline "{pipeline_name}"'
    if version:
        header += f' {version}'
    if manifest:
        status = manifest.get('status', '')
        if status:
            header += f' - {status}'
    lines = [f'    %% {header}']
    run_context = _run_context(manifest)
    if run_context:
        lines.append(f'    %% {run_context}')
    return lines


def _durations_by_operator(manifest):
    '''Returns a map of operator name to its total duration in seconds in the run.
    An operator may run several times in a pipeline (e.g. two VQA passes):
    its durations are added.'''
    durations = {}
    if not manifest:
        return durations
    for op in manifest.get('operations', []):
        name = op.get('operator')
        duration = op.get('duration_seconds')
        if name is not None and isinstance(duration, (int, float)):
            durations[name] = durations.get(name, 0) + duration
    return durations


def _models_by_operator(operations):
    '''Returns a map of operator name to the model of its params in the pipeline'''
    models = {}
    for operation in operations or []:
        name = operation.get('operator')
        model = (operation.get('params') or {}).get('model', '')
        if name and model:
            models.setdefault(name, model)
    return models


def _model_line(model):
    '''The line of a model in a node: a link to the model card when available.
    Single quotes are used so that the link stays safe inside a quoted label'''
    url = model_url(model)
    if url:
        return f"<a href='{url}'>{_escape(model)}</a>"
    return _escape(model)


def build_mermaid(pipeline_name, operations, manifest=None, version=''):
    '''
    Builds a mermaid flowchart of the given pipeline.

    operations: the list of operations of a pipeline as defined in the collections file
    manifest: the run manifest of an actual run (written by run_pipeline);
        when given, each operation is annotated with the duration it actually took,
        and the header records the run context (date, host, gpu)
    version: optional pipeline version (e.g. "v5") recorded in the header
    '''
    durations = _durations_by_operator(manifest)
    manifest = manifest or {}

    lines = [INIT_DIRECTIVE, 'flowchart LR']
    lines.extend(_header(pipeline_name, manifest, version))

    for i, operation in enumerate(operations):
        operator_name = operation.get('operator', '')
        label = _escape(operator_name or f'operation {i + 1}')
        details = []
        model = (operation.get('params') or {}).get('model', '')
        if model:
            details.append(_model_line(model))
        duration = duration_line(durations.get(operator_name))
        if duration:
            details.append(duration)
        if details:
            label += '<br/>' + '<br/>'.join(details)
        lines.append(f'    op{i}["{label}"]')

    for i in range(len(operations) - 1):
        lines.append(f'    op{i} --> op{i + 1}')

    # each node links to the operator card of its operator
    for i, operation in enumerate(operations):
        operator_name = operation.get('operator', '')
        if operator_name:
            lines.append(f'    click op{i} "{operator_url(operator_name)}"')

    return '\n'.join(lines) + '\n'


def build_mermaid_from_diagram(pipeline_name, diagram, operations=None, manifest=None, version=''):
    '''
    Builds a mermaid flowchart (top to bottom) from an explicit diagram definition:
    the diagram property of a pipeline in the collections file.

    The diagram is a set of named nodes, optionally grouped into titled branches,
    linked by a set of edges. When the diagram declares a title, it is drawn
    at the top of the diagram as a caption, with the version and the context
    of the run appended. A node can reference an operator of the pipeline
    (by its operator property): it then links to the operator card, shows the
    model of that operator (linked to the model card when it is a hugging face
    identifier) and, when a manifest is given, the total duration the operator
    took in that run. A node can also carry a link (its link property, a url): it then shows a line below the label, its link_label (or "link"), linked to that url - e.g. the input node of a pipeline, with a line "data audit" linking to the data audit page. A node can also carry checks (short verifications of the
    step), drawn as diamonds in the node (green for the auto checks, amber for
    the manual ones), referenced in a key below the diagram, which also records
    the total elapsed and the real-time ratio of the run (the watch time over
    the elapsed, when the diagram declares its watch time).

    Example of a diagram definition:

    {
        "title": "ISSA pipeline",
        "watch_time_hours": 144,
        "nodes": [
            {"id": "input", "label": "Input video collection(s)",
             "link": "data_audit.html", "link_label": "data audit"},
            {"id": "compress", "label": "Compress videos", "operator": "transcode_clips_ffmpeg"},
            {"id": "vad", "label": "Active Voice Detection",
             "operator": "detect_speech_vad", "branch": "Transcription",
             "checks": ["Manual check"]}
        ],
        "edges": [["input", "compress"], ["compress", "vad"]]
    }
    '''
    durations = _durations_by_operator(manifest)
    models = _models_by_operator(operations)
    manifest = manifest or {}

    lines = [INIT_DIRECTIVE, 'flowchart TB']
    lines.extend(_header(pipeline_name, manifest, version))

    nodes = diagram.get('nodes', [])
    node_ids = {node.get('id') for node in nodes}

    # the nodes of each branch, in order of appearance
    branches = {}
    for node in nodes:
        branch = node.get('branch', '')
        if branch:
            branches.setdefault(branch, []).append(node)

    def link_line(node):
        '''The line of a node link: a line below the label, the link to its url.
        Single quotes are used so that the link stays safe inside a quoted label'''
        link = str(node.get('link', '')).replace('"', "'")
        text = _escape(node.get('link_label') or 'link')
        return f"<a href='{link}'>{text}</a>"

    def node_label(node):
        label = _escape(node.get('label') or node['id'])
        checks = node.get('checks', [])
        if checks:
            label += ' ' + ' '.join(check_symbol(check) for check in checks)
        details = []
        if node.get('link'):
            details.append(link_line(node))
        model = models.get(node.get('operator', ''))
        if model:
            details.append(_model_line(model))
        duration = duration_line(durations.get(node.get('operator')))
        if duration:
            details.append(duration)
        if details:
            label += '<br/>' + '<br/>'.join(details)
        return label

    def node_line(node, indent):
        return f'{indent}{node["id"]}["{node_label(node)}"]'

    for i, (branch_title, branch_nodes) in enumerate(branches.items()):
        lines.append(f'    subgraph branch{i + 1}["{_escape(branch_title)}"]')
        lines.append('        direction TB')
        for node in branch_nodes:
            lines.append(node_line(node, '        '))
        lines.append('    end')

    for node in nodes:
        if not node.get('branch'):
            lines.append(node_line(node, '    '))

    for edge in diagram.get('edges', []):
        lines.append(f'    {edge[0]} --> {edge[1]}')

    # each node links to the operator card of its operator
    for node in nodes:
        operator_name = node.get('operator', '')
        if operator_name:
            lines.append(f'    click {node["id"]} "{operator_url(operator_name)}"')

    # the title, drawn as a caption above the first node of the diagram,
    # with the version and the context of the run appended
    title = diagram.get('title', '')
    if title and 'title' not in node_ids:
        title_label = f'<b>{_escape(title)}'
        if version:
            title_label += f' {version}'
        title_label += '</b>'
        run_context = _run_context(manifest)
        if run_context:
            title_label += f'<br/>{_escape(run_context)}'
        lines.append('    classDef title fill:#263238,stroke:#263238,color:#ECEFF1')
        lines.append(f'    title["{title_label}"]')
        lines.append('    class title title')
        lines.append(f'    title ~~~ {nodes[0]["id"]}')

    # the key: the checks used in the diagram, and when a manifest is given,
    # the total elapsed and the real-time ratio of the run
    key_lines = []
    checks_in_order = {}
    for node in nodes:
        for check in node.get('checks', []):
            checks_in_order.setdefault(str(check).lower(), check)
    for check in checks_in_order.values():
        key_lines.append(f'{check_symbol(check)} {check}')

    if manifest:
        total = format_duration(manifest.get('duration_seconds'))
        if total:
            total_line = f'\u23f1 total elapsed: {total}'
            watch_time = diagram.get('watch_time_hours')
            elapsed = manifest.get('duration_seconds')
            if (isinstance(watch_time, (int, float)) and watch_time > 0
                    and isinstance(elapsed, (int, float)) and elapsed > 0):
                ratio = watch_time / (elapsed / 3600)
                total_line += f' - {ratio:.1f}\u00d7 realtime ({watch_time:g}h of content)'
            key_lines.append(total_line)

    if key_lines:
        lines.append('    classDef key fill:#ECEFF1,stroke:#90A4AE')
        label = '<br/>'.join(_escape(line) for line in key_lines)
        lines.append(f'    legend["{label}"]')
        lines.append('    class legend key')

        # the key is tied to a terminal node with an invisible link,
        # so it is placed at the bottom of the diagram without an arrow
        outgoing = set(edge[0] for edge in diagram.get('edges', []))
        terminal = next((node['id'] for node in nodes if node['id'] not in outgoing), None)
        if terminal:
            lines.append(f'    {terminal} ~~~ legend')

    return '\n'.join(lines) + '\n'

from ..base.operator import Operator
from ..base.diagram import build_mermaid, build_mermaid_from_diagram, is_valid_node_id
from pathlib import Path

DEFAULT_PIPELINE_NAME = 'default'

class MakePipelineDiagram(Operator):
    '''Generate a mermaid flowchart of a pipeline, annotated with the measured durations of a run when a run manifest is available'''

    def get_supported_arguments(self):
        ret = super().get_supported_arguments()
        ret['verbose'] = True
        return ret

    def _apply(self):
        ret = None

        pipeline_name = self.get_param('pipeline', DEFAULT_PIPELINE_NAME)
        pipelines = self.context['collections_meta'].get('pipelines', {})

        if pipeline_name not in pipelines:
            available = ', '.join(pipelines.keys()) if pipelines else 'none'
            self._error(f'No pipeline named "{pipeline_name}" in the collections file. Available pipelines: {available}')

        pipeline = pipelines[pipeline_name]
        operations = pipeline.get('operations', [])

        if not isinstance(operations, list):
            self._error(f'The operations of pipeline "{pipeline_name}" should be an array.')

        diagram = pipeline.get('diagram', None)

        manifest = self._load_manifest(pipeline_name)

        if manifest:
            self._log(f'Annotating the diagram with the run of {manifest.get("started_at", "?")} (status: {manifest.get("status", "?")})')
        else:
            self._log('No run manifest found, the diagram shows the pipeline structure only')

        version = self.get_param('version', '')
        if diagram:
            self._check_diagram(pipeline_name, diagram)
            mermaid = build_mermaid_from_diagram(pipeline_name, diagram, operations, manifest, version)
        else:
            mermaid = build_mermaid(pipeline_name, operations, manifest, version)

        output_path = self._get_output_path(pipeline_name)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(mermaid)

        self._log(f'Pipeline diagram written to {output_path}')

        return ret

    def _check_diagram(self, pipeline_name, diagram):
        '''Validates the diagram definition of a pipeline'''
        position = f'the diagram of pipeline "{pipeline_name}"'

        if not isinstance(diagram, dict):
            self._error(f'{position} should be an object.')

        nodes = diagram.get('nodes', [])
        if not isinstance(nodes, list) or not nodes:
            self._error(f'{position} should have a non-empty nodes array.')

        node_ids = set()
        for i, node in enumerate(nodes):
            where = f'the node #{i + 1} of {position}'
            if not isinstance(node, dict):
                self._error(f'{where} should be an object.')
            node_id = node.get('id', '')
            if not is_valid_node_id(node_id):
                self._error(f'{where} has an invalid id: "{node_id}" (a letter, then letters, digits, _ or -).')
            if node_id in node_ids:
                self._error(f'{where} duplicates the id "{node_id}".')
            node_ids.add(node_id)

            link = node.get('link', '')
            if link and not isinstance(link, str):
                self._error(f'{where} has an invalid link: {link!r} (a url).')
            link_label = node.get('link_label', '')
            if link_label and not isinstance(link_label, str):
                self._error(f'{where} has an invalid link label: {link_label!r} (text).')

        edges = diagram.get('edges', [])
        if not isinstance(edges, list):
            self._error(f'{position} should have an edges array.')
        for i, edge in enumerate(edges):
            where = f'the edge #{i + 1} of {position}'
            if not isinstance(edge, list) or len(edge) != 2:
                self._error(f'{where} should be an array of two node ids.')
            for node_id in edge:
                if node_id not in node_ids:
                    self._error(f'{where} references the unknown node "{node_id}".')

        watch_time = diagram.get('watch_time_hours')
        if watch_time is not None and not (isinstance(watch_time, (int, float)) and watch_time > 0):
            self._error(f'{position} has an invalid watch_time_hours: {watch_time!r} (a positive number of hours).')

    def _load_manifest(self, pipeline_name):
        '''Returns the run manifest to use: the manifest parameter when set,
        otherwise the latest run manifest of this pipeline under _runs/ next to the collections file'''
        collections_parent = self.context['collections_path'].parent

        manifest_param = self.get_param('manifest', '')
        if manifest_param:
            manifest_path = Path(manifest_param)
            if not manifest_path.is_absolute():
                manifest_path = collections_parent / manifest_param
            if not manifest_path.is_file():
                self._error(f'The run manifest file was not found: {manifest_path}')
            return self.read_json(manifest_path)

        runs_dir = collections_parent / '_runs'
        if not runs_dir.is_dir():
            return None

        prefix = self._sluggify(pipeline_name)
        candidates = [f for f in runs_dir.glob(f'{prefix}-*.json') if f.is_file()]

        if not candidates:
            return None

        # the run manifests are named <pipeline>-<utc timestamp>.json,
        # so the latest run is the one with the greatest file name
        latest = max(candidates, key=lambda f: f.name)
        return self.read_json(latest)

    def _get_output_path(self, pipeline_name):
        '''Where the diagram is written: the output parameter when set,
        otherwise pipeline-<pipeline>[-<version>].mmd next to the collections file'''
        output_param = self.get_param('output', '')
        collections_parent = self.context['collections_path'].parent
        if output_param:
            output_path = Path(output_param)
            if not output_path.is_absolute():
                output_path = collections_parent / output_path
            return output_path

        version = self.get_param('version', '')
        suffix = f'-{version}' if version else ''
        return collections_parent / f'pipeline-{self._sluggify(pipeline_name)}{suffix}.mmd'

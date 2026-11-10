from ..base.operator import Operator
from ..base.runinfo import get_run_info
from importlib import import_module
import copy
import inspect
import time
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_PIPELINE_NAME = 'default'

class RunPipeline(Operator):
    '''Run a series of operators defined in a pipeline of the collections file'''

    def get_supported_arguments(self):
        ret = super().get_supported_arguments()
        ret['filter'] = True
        ret['verbose'] = True
        ret['skip'] = True
        return ret

    def _apply(self):
        ret = None

        pipeline_name = self.get_param('pipeline', DEFAULT_PIPELINE_NAME)
        pipelines = self.context['collections_meta'].get('pipelines', {})

        if pipeline_name not in pipelines:
            available = ', '.join(pipelines.keys()) if pipelines else 'none'
            self._error(f'No pipeline named "{pipeline_name}" in the collections file. Available pipelines: {available}')

        operations = pipelines[pipeline_name].get('operations', [])

        if not isinstance(operations, list):
            self._error(f'The operations of pipeline "{pipeline_name}" should be an array.')

        self._log(f'Running pipeline "{pipeline_name}" ({len(operations)} operations)')

        prepared_operations = self._prepare_operations(operations, pipeline_name)

        self._begin_run(pipeline_name)

        for i, operation_run in enumerate(prepared_operations):
            self._run_operation(operation_run, i + 1, len(prepared_operations))

        self._end_run()

        return ret

    def _prepare_operations(self, operations, pipeline_name):
        '''Validates all the operations before running any of them, then returns the operator instances and contexts to run'''
        ret = []

        stop_before_operator_name = self.get_param('stop_before', '')

        for i, operation in enumerate(operations):
            position = f'operation #{i + 1} of pipeline "{pipeline_name}"'

            if not isinstance(operation, dict):
                self._error(f'The {position} should be an object.')
                
            operator_name = operation.get('operator', None)
            if not operator_name or not isinstance(operator_name, str):
                self._error(f'The {position} is missing its operator property.')

            if operation.get('stop_before', 0) or operator_name == stop_before_operator_name:
                self._warn(f'STOP before {position}')
                break

            if operator_name == self._get_operator_name():
                self._error(f'Pipelines cannot run other pipelines (the {position} uses {operator_name}).')

            operation_params = operation.get('params', {})
            if not isinstance(operation_params, dict):
                self._error(f'The params of the {position} should be an object.')

            operator = self._get_operator_instance(operator_name)

            self._check_operation_params(operation_params, operator_name, operator)

            operation_exclude = self._check_operation_exclude(operation, position, operator_name, operator)

            ret.append({
                'operator_name': operator_name,
                'operator': operator,
                'params': operation_params,
                'exclude': operation_exclude,
                'context': self._make_operation_context(operation_params, operator_name),
            })

        return ret

    def _check_operation_params(self, operation_params, operator_name, operator):
        params_path = operator._get_operator_folder_path() / 'params.json'
        supported_param_names = set(self.read_json(params_path).keys()) if params_path.exists() else set()

        unsupported_param_names = [k for k in operation_params.keys() if k not in supported_param_names]

        if unsupported_param_names:
            supported = ', '.join(sorted(supported_param_names)) if supported_param_names else 'none'
            self._error(f'Parameter `{unsupported_param_names[0]}` is not supported by operator {operator_name}. Supported parameters: {supported}')

    def _check_operation_exclude(self, operation, position, operator_name, operator):
        '''Validates the exclude expression of an operation, returns it ('' when not provided)'''
        ret = ''

        if 'exclude' in operation:
            ret = operation['exclude']
            if not isinstance(ret, str):
                self._error(f'The exclude of the {position} should be a string.')
            if not operator.get_supported_arguments().get('filter', False):
                self._error(f'Operator {operator_name} does not support the -e exclude argument; the {position} will process all its inputs.')

        return ret

    def _make_operation_context(self, operation_params, operator_name):
        '''Returns a context where the params of the operation supersede the collections-level params; the environment variables are applied by the operator itself afterwards'''
        collections_meta = dict(self.context['collections_meta'])
        meta_params = dict(collections_meta.get('params', {}))
        operator_params = dict(meta_params.get(operator_name, {}))
        operator_params.update(operation_params)
        meta_params[operator_name] = operator_params
        collections_meta['params'] = meta_params

        ret = dict(self.context, collections_meta=collections_meta)
        return ret

    def _get_operator_instance(self, operator_name):
        ret = None

        operator_module_path = f'operators.{operator_name}.operator'
        try:
            operator_module = import_module(operator_module_path)
        except ModuleNotFoundError:
            self._error(f'Operator not found: {operator_name}')

        for name, obj in operator_module.__dict__.items():
            if not (isinstance(obj, type) and issubclass(obj, Operator)): continue
            if inspect.isabstract(obj): continue
            ret = obj()
            break

        if ret is None:
            self._error(f'No concrete operator found in {operator_module_path}')

        return ret

    def _run_operation(self, operation_run, position, total):
        operator = operation_run['operator']
        operator_name = operation_run['operator_name']

        operator.set_context(operation_run['context'])

        if not operator.get_supported_arguments().get('filter', False) and self._get_framesense_argument('filter'):
            self._error(f'Operator {operator_name} does not support the -f filter argument; the operation will process all its inputs.')

        if not operator.get_supported_arguments().get('filter', False) and self._get_framesense_argument('exclude'):
            self._error(f'Operator {operator_name} does not support the -e exclude argument; the operation will process all its inputs.')

        operation_exclude = operation_run.get('exclude', '')
        if operation_exclude:
            # the exclude expression of the operation is added to the -e one of the command line
            args_with_exclude = copy.copy(operator.context['command_args'])
            args_with_exclude.exclude = '|'.join(e for e in [self._get_framesense_argument('exclude'), operation_exclude] if e)
            operator.context['command_args'] = args_with_exclude

        if not operator.get_supported_arguments().get('skip', False) and self._is_skip():
            self._warn(f'Operator {operator_name} does not support the -k skip argument; the operation will stop at the first input which fails processing.')
            args_without_skip = copy.copy(operator.context['command_args'])
            args_without_skip.skip = False
            operator.context['command_args'] = args_without_skip

        self._log(f'[{position}/{total}] running {operator_name}...')

        self._start_operation_record(operator_name, operation_run)

        t0 = time.time()
        operator.apply()
        duration = time.time() - t0

        self._end_operation_record(duration)

        self._log(f'[{position}/{total}] {operator_name} done (in {int(duration)} s.)')

    def _begin_run(self, pipeline_name):
        '''Starts recording the run: what is run, when and on what hardware'''
        self._run_state = {
            'pipeline': pipeline_name,
            'status': 'failed',
            'started_at': self._utc_now(),
            'started_time': time.time(),
            'filter': self._get_framesense_argument('filter', ''),
            'exclude': self._get_framesense_argument('exclude', ''),
            'skip': self._is_skip(),
            'collections': [
                {'id': col['id'], 'path': str(col['attributes'].get('path', ''))}
                for col in self.context['collections']
            ],
            'operations': []
        }

    def _end_run(self):
        '''Marks the run as completed, once every operation has run'''
        self._run_state['status'] = 'completed'

    def _start_operation_record(self, operator_name, operation_run):
        '''Adds the current operation to the run recording, started with no duration yet'''
        self._run_state['operations'].append({
            'operator': operator_name,
            'params': operation_run.get('params', {}),
            'exclude': operation_run.get('exclude', ''),
            'started_at': self._utc_now(),
            'duration': None,
            'status': 'running'
        })

    def _end_operation_record(self, duration):
        '''Completes the record of the last operation with its measured duration'''
        operation = self._run_state['operations'][-1]
        operation['duration'] = duration
        operation['status'] = 'completed'

    def _after_apply(self):
        super()._after_apply()
        # called from a finally clause in apply(), so the manifest is written
        # even when an operation fails and exits the process
        self._write_run_manifest()

    def _write_run_manifest(self):
        '''Writes the run manifest: what was run, when, on what hardware, and how long it took'''
        run_state = getattr(self, '_run_state', None)
        if not run_state:
            return

        manifest = {
            'pipeline': run_state['pipeline'],
            'status': run_state['status'],
            'started_at': run_state['started_at'],
            'finished_at': self._utc_now(),
            'duration_seconds': round(time.time() - run_state['started_time'], 2),
            'filter': run_state['filter'],
            'exclude': run_state['exclude'],
            'skip': run_state['skip'],
            'collections': run_state['collections']
        }
        manifest.update(get_run_info(self.context['framesense_folder_path']))
        manifest['operations'] = [
            {
                'operator': op['operator'],
                'params': op['params'],
                'exclude': op['exclude'],
                'started_at': op['started_at'],
                'duration_seconds': round(op['duration'], 2) if op['duration'] is not None else None,
                'status': op['status']
            }
            for op in run_state['operations']
        ]

        try:
            manifest_path = self._get_run_manifest_path()
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            self.write_json(manifest_path, manifest)
        except OSError as e:
            self._warn(f'Could not write the run manifest: {e}')
            return

        self._log(f'Run manifest written to {manifest_path}')

    def _get_run_manifest_path(self):
        '''Where the run manifest is written: the run_manifest_path parameter when set,
        otherwise _runs/<pipeline>-<utc timestamp>.json next to the collections file'''
        custom_path = self.get_param('run_manifest_path', '')
        collections_parent = self.context['collections_path'].parent
        if custom_path:
            manifest_path = Path(custom_path)
            if not manifest_path.is_absolute():
                manifest_path = collections_parent / manifest_path
            return manifest_path

        timestamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        pipeline_name = self._sluggify(self._run_state['pipeline'])
        return collections_parent / '_runs' / f'{pipeline_name}-{timestamp}.json'

    def _utc_now(self):
        return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

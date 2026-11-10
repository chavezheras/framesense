# Unit tests for the run information helpers of the base operator (operators/base/runinfo.py).

import os
import re
import sys
import unittest
from pathlib import Path

# import the base helpers from the repository root, whatever the working directory
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from operators.base import runinfo

SLURM_ENV = [
    'SLURM_JOB_ID',
    'SLURM_JOB_NAME',
    'SLURM_JOB_NODELIST',
    'SLURM_JOB_PARTITION',
    'SLURM_NNODES',
    'SLURM_NPROCS'
]


class SlurmInfoTestCase(unittest.TestCase):
    '''get_slurm_info: reports the slurm job context, None when not under slurm'''

    def setUp(self):
        # save and clear the slurm environment, whatever the test runner itself is running under
        self._saved_env = {env: os.environ.pop(env, None) for env in SLURM_ENV}

    def tearDown(self):
        for env, value in self._saved_env.items():
            if value is None:
                os.environ.pop(env, None)
            else:
                os.environ[env] = value

    def test_none_when_not_running_under_slurm(self):
        self.assertIsNone(runinfo.get_slurm_info())

    def test_reports_the_set_slurm_environment(self):
        os.environ['SLURM_JOB_ID'] = '12345'
        os.environ['SLURM_JOB_PARTITION'] = 'interruptible_gpu'
        os.environ['SLURM_JOB_NODELIST'] = 'gpu[01-04]'
        info = runinfo.get_slurm_info()
        self.assertEqual(info, {
            'job_id': '12345',
            'partition': 'interruptible_gpu',
            'nodes': 'gpu[01-04]'
        })


class HostInfoTestCase(unittest.TestCase):
    '''get_host_info: reports the hostname, the platform and the python version'''

    def test_reports_the_host_information(self):
        info = runinfo.get_host_info()
        self.assertEqual(set(info.keys()), {'hostname', 'platform', 'python'})
        self.assertEqual(info['hostname'], os.uname().nodename)
        self.assertEqual(info['python'], sys.version.split()[0])


class GpuInfoTestCase(unittest.TestCase):
    '''get_gpu_info: the gpu names when there are any, None otherwise'''

    def test_returns_a_string_or_none(self):
        info = runinfo.get_gpu_info()
        self.assertTrue(info is None or isinstance(info, str))


class GitInfoTestCase(unittest.TestCase):
    '''get_git_hash and get_framesense_version: the provenance of the framesense repository'''

    def test_git_hash_of_the_repository(self):
        repo_path = Path(__file__).resolve().parent.parent.parent
        git_hash = runinfo.get_git_hash(repo_path)
        self.assertIsNotNone(git_hash)
        self.assertRegex(git_hash, r'^[0-9a-f]+')

    def test_git_hash_none_outside_a_repository(self):
        self.assertIsNone(runinfo.get_git_hash(Path('/tmp')))

    def test_framesense_version_of_the_repository(self):
        repo_path = Path(__file__).resolve().parent.parent.parent
        version = runinfo.get_framesense_version(repo_path)
        self.assertIsInstance(version, str)
        self.assertNotEqual(version, '')


class RunInfoTestCase(unittest.TestCase):
    '''get_run_info: gathers the whole provenance of the current run'''

    def test_reports_the_expected_sections(self):
        repo_path = Path(__file__).resolve().parent.parent.parent
        info = runinfo.get_run_info(repo_path)
        self.assertEqual(set(info.keys()), {'framesense', 'host', 'gpu', 'slurm'})
        self.assertEqual(set(info['framesense'].keys()), {'version', 'git_hash'})


if __name__ == '__main__':
    unittest.main()

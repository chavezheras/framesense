"""
Run information helpers for FrameSense.

Pure helpers gathering the provenance of a run: software versions,
the host, the gpu and the slurm job context. Used by run_pipeline
to write its run manifest, and by make_pipeline_diagram to annotate
its diagrams with the data of an actual run.
"""

import os
import platform
import socket
import subprocess
from pathlib import Path


def get_git_hash(repo_path):
    '''Short git commit hash of the given repository, None when not available'''
    try:
        result = subprocess.run(
            ['git', 'rev-parse', '--short', 'HEAD'],
            capture_output=True, text=True, cwd=str(repo_path)
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def get_framesense_version(framesense_folder_path):
    '''Latest release tag of the given repository, 'unknown' when not available'''
    try:
        result = subprocess.run(
            ['git', 'describe', '--tags', '--abbrev=0'],
            capture_output=True, text=True, cwd=str(framesense_folder_path)
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return 'unknown'


def get_host_info():
    '''Hostname, platform and python version of the host running the pipeline'''
    return {
        'hostname': socket.gethostname(),
        'platform': platform.platform(),
        'python': platform.python_version()
    }


def get_gpu_info():
    '''Names of the gpus visible to this process, None when there are none'''
    try:
        result = subprocess.run(
            ['nvidia-smi', '--query-gpu=name', '--format=csv,noheader'],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            gpu_names = [name.strip() for name in result.stdout.splitlines() if name.strip()]
            if gpu_names:
                return ', '.join(gpu_names)
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def get_slurm_info():
    '''The slurm job context when running under slurm, None otherwise'''
    slurm_env = {
        'job_id': 'SLURM_JOB_ID',
        'job_name': 'SLURM_JOB_NAME',
        'nodes': 'SLURM_JOB_NODELIST',
        'partition': 'SLURM_JOB_PARTITION',
        'nnodes': 'SLURM_NNODES',
        'cpus': 'SLURM_NPROCS'
    }
    info = {key: os.environ[env] for key, env in slurm_env.items() if os.environ.get(env)}
    return info or None


def get_run_info(framesense_folder_path):
    '''Gathers the provenance of the current run: framesense versions, host, gpu and slurm context'''
    return {
        'framesense': {
            'version': get_framesense_version(framesense_folder_path),
            'git_hash': get_git_hash(framesense_folder_path)
        },
        'host': get_host_info(),
        'gpu': get_gpu_info(),
        'slurm': get_slurm_info()
    }

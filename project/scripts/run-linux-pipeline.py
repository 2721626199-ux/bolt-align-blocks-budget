#!/usr/bin/env python3
"""Resume build validation and measurements using persistent named containers."""
import argparse
import hashlib
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent.parent
p = argparse.ArgumentParser()
p.add_argument('--docker-config', type=Path)
p.add_argument('--docker-host')
p.add_argument('--new-run', action='store_true')
p.add_argument('--build-container', default='bolt-course-builder-249c0fc')
a = p.parse_args()
docker = ['docker']
if a.docker_config:
    docker += ['--config', str(a.docker_config.resolve())]
if a.docker_host:
    docker += ['--host', a.docker_host]
state_path = ROOT / 'build/linux-pipeline-state.json'
if state_path.exists() and not a.new_run:
    state = json.loads(state_path.read_text())
else:
    state = {'run_id': datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}
run_id = state['run_id']
run_dir = ROOT / 'results' / ('pipeline-' + run_id)
run_dir.mkdir(parents=True, exist_ok=True)
experiment_name = 'linux-experiment-' + run_id
experiment = '/project/results/' + experiment_name
evidence = '/project/results/pipeline-' + run_id

def checkpoint():
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=2) + '\n')

def run(args, capture=True, check=True):
    return subprocess.run(docker + args, cwd=ROOT, capture_output=capture,
                          text=True, check=check)

def wait_for(name):
    code = int(run(['wait', name]).stdout.strip())
    log = run(['logs', name], check=False)
    (run_dir / (name + '.log')).write_text(log.stdout + log.stderr)
    if code:
        raise RuntimeError(name + ' exited with ' + str(code) + '; inspect its retained log')

def phase(label, command):
    name = 'bolt-course-' + label + '-' + run_id.lower()
    found = run(['container', 'inspect', name], check=False)
    if found.returncode:
        run(['run', '--detach', '--name', name,
             '--label', 'org.bolt-course.project=yi-249c0fc',
             '--mount', 'type=bind,source=' + str(ROOT / 'results') + ',target=/project/results',
             'bolt-course:prototype', *command])
    else:
        info = json.loads(found.stdout)[0]
        if info['Config']['Labels'].get('org.bolt-course.project') != 'yi-249c0fc':
            raise RuntimeError('existing container belongs to a different project')
    state[label + '_container'] = name
    checkpoint()
    print('Waiting for ' + label + ': ' + name, flush=True)
    wait_for(name)
    state[label] = 'passed'
    checkpoint()

checkpoint()
print('Waiting for persistent Linux tool build', flush=True)
wait_for(a.build_container)
if not state.get('image_ready'):
    frozen_patch = ROOT / 'build' / ('applied-patch-' + run_id + '.patch')
    run(['cp', a.build_container + ':/tmp/bolt-course.patch', str(frozen_patch)])
    patch_digest = hashlib.sha256((ROOT / 'patches/bolt-optimization.patch').read_bytes()).hexdigest()
    if hashlib.sha256(frozen_patch.read_bytes()).hexdigest() != patch_digest:
        raise RuntimeError('the compiled container patch differs from the current source patch')
    state['patch_sha256'] = patch_digest
    state['build_container'] = a.build_container
    run(['commit', a.build_container, 'bolt-course:built'], capture=False)
    run(['build', '--platform', 'linux/amd64', '-f', 'docker/Dockerfile.runtime',
         '-t', 'bolt-course:prototype', '.'], capture=False)
    state['image_ready'] = True
    state['image_id'] = run(['image', 'inspect', 'bolt-course:prototype',
                             '--format', '{{.Id}}']).stdout.strip()
    checkpoint()
phase('correctness', ['python3', 'scripts/test-alignment.py', '--tools', '/opt/bolt/bin',
                      '--baseline', '/opt/bolt-baseline/bin/llvm-bolt',
                      '--output', evidence + '/correctness'])
phase('environment', ['python3', 'scripts/collect-environment.py', evidence + '/environment.json'])
phase('prepare', ['python3', 'scripts/prepare-experiments.py', '--output', experiment, '--budget', '2'])
cpu = run(['run', '--rm', 'bolt-course:prototype', 'python3', '-c',
           'import os; print(min(os.sched_getaffinity(0)))']).stdout.strip()
phase('measure', ['python3', 'scripts/benchmark.py', experiment + '/manifest.json',
                  '--output', evidence + '/measurements', '--repeats', '15',
                  '--cpu', cpu, '--with-placebo'])
phase('ablation-prepare', ['python3', 'scripts/prepare-ablation.py',
                          '--experiment', experiment,
                          '--output', evidence + '/ablation/prepared'])
phase('ablation-measure', ['python3', 'scripts/benchmark.py',
                          evidence + '/ablation/prepared/manifest.json',
                          '--output', evidence + '/ablation/measurements',
                          '--repeats', '15', '--cpu', cpu, '--with-placebo'])
state['experiment_dir'] = str(ROOT / 'results' / experiment_name)
state['evidence_dir'] = str(run_dir)
state['measurement_complete'] = True
checkpoint()
print(json.dumps(state, indent=2), flush=True)

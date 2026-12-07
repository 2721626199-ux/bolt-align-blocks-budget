#!/usr/bin/env python3
"""Prepare the evaluated skewed control with the delivered BOLT tools.

Run inside the submission image (or any Linux x86-64 environment with the two
BOLT builds). Each variant is correctness-checked on an independent test input
before it enters the manifest; no timing is collected here.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess

from elf_utils import executable_image

ROOT = Path(__file__).resolve().parent.parent
p = argparse.ArgumentParser()
p.add_argument('--output', type=Path, required=True)
p.add_argument('--budget', type=int, default=2)
p.add_argument('--baseline-tool', default='/opt/bolt-baseline/bin/llvm-bolt')
p.add_argument('--candidate-tool', default='/opt/bolt/bin/llvm-bolt')
p.add_argument('--train-rounds', type=int, default=2000)
p.add_argument('--test-rounds', type=int, default=20000)
p.add_argument('--iterations', type=int, default=8)
p.add_argument('--mode', default='b')
p.add_argument('--legacy', action='store_true',
               help='compatibility flag; this retained script always uses delivered legacy options')
a = p.parse_args()
if platform.system() != 'Linux':
    p.error('actual Linux execution is required')
if not 0 <= a.budget <= 100:
    p.error('--budget must be 0..100')
a.output.mkdir(parents=True, exist_ok=False)
out = a.output.resolve()

COMMON = ['--reorder-blocks=ext-tsp', '--reorder-functions=cdsort',
          '--split-functions']
BUDGET = f'--align-blocks-budget-percent={a.budget}'


def run(name, command, timeout=900):
    result = subprocess.run([str(x) for x in command], capture_output=True,
                            timeout=timeout)
    (out / (name + '.log')).write_bytes(result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError(f'{name} failed: see {out / (name + ".log")}')
    return result.stdout


source = ROOT / 'workloads/frontend-skewed.cpp'
if not source.is_file():
    raise FileNotFoundError(source)
compile_cmd = ['clang++', '-O2', '-g', '-fno-omit-frame-pointer', '-fno-pie',
               '-no-pie', '-fuse-ld=lld', '-Wl,--emit-relocs', '-std=c++17',
               '-fno-unroll-loops', str(source)]
train_args = [str(a.train_rounds), str(a.iterations), a.mode, '17']
test_args = [str(a.test_rounds), str(a.iterations), a.mode, '43']

original = out / 'skewed.original'
instrumented = out / 'skewed.instrumented'
profile = out / 'skewed.fdata'
run('compile', compile_cmd + ['-o', original])
run('instrument', [a.baseline_tool, original, '-o', instrumented,
                   '--instrument', '--instrumentation-file=' + str(profile),
                   '--instrumentation-binpath=' + str(instrumented)])
if profile.exists():
    raise ValueError('profile already exists; use a fresh --output directory')
expected_train = run('train-original', [original, *train_args])
if run('train-instrumented', [instrumented, *train_args]) != expected_train:
    raise ValueError('instrumented training output mismatch')
if not profile.exists() or not profile.stat().st_size:
    raise RuntimeError('instrumentation produced no profile')
profile.chmod(0o644)

# Only flags that the original patched BOLT in the submitted image accepts.
# 'candidate' is the original worst-case-reservation budget policy.
policies = [
    ('baseline', a.baseline_tool, ['--align-blocks']),
    ('candidate', a.candidate_tool, ['--align-blocks', BUDGET]),
    ('no-block-alignment', a.baseline_tool, []),
    ('guard-0', a.candidate_tool,
     ['--align-blocks', BUDGET, '--align-blocks-budget-min-function-size=0']),
    ('guard-2048', a.candidate_tool,
     ['--align-blocks', BUDGET, '--align-blocks-budget-min-function-size=2048']),
    ('guard-4096', a.candidate_tool,
     ['--align-blocks', BUDGET, '--align-blocks-budget-min-function-size=4096']),
    ('guard-8192', a.candidate_tool,
     ['--align-blocks', BUDGET, '--align-blocks-budget-min-function-size=8192']),
]

expected = run('test-original', [original, *test_args])
commands = {'original': [str(original), *test_args]}
record = []
for name, tool, flags in policies:
    binary = out / ('skewed.' + name)
    command = [tool, original, '--data', profile, '-o', binary, *COMMON, *flags]
    run('prepare-' + name, command)
    test_command = [str(binary), *test_args]
    if run('test-' + name, test_command) != expected:
        raise ValueError('ablation correctness mismatch: ' + name)
    commands[name] = test_command
    section_log = run('sections-' + name, ['size', '-A', binary])
    text_bytes = sum(int(line.split()[1]) for line in section_log.decode().splitlines()
                     if line.split() and line.split()[0].startswith('.text'))
    record.append({'policy': name, 'tool': tool, 'flags': flags,
                   'command': [str(x) for x in command],
                   'text_bytes': text_bytes,
                   'file_bytes': binary.stat().st_size,
                   'sha256': hashlib.sha256(binary.read_bytes()).hexdigest(),
                   'executable_image_matches_baseline': None})

base_image = executable_image(out / 'skewed.baseline')
for item in record:
    binary = out / ('skewed.' + item['policy'])
    item['executable_image_matches_baseline'] = executable_image(binary) == base_image

manifest = {'workloads': [{'name': 'frontend-skewed', 'commands': commands}]}
(out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
metadata = {
    'platform': platform.platform(),
    'cpu_count': os.cpu_count(),
    'workload_source': str(source),
    'workload_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
    'patch_sha256': {'bolt-optimization.patch': hashlib.sha256(
        (ROOT / 'patches/bolt-optimization.patch').read_bytes()).hexdigest()},
    'mode': 'legacy',
    'common_bolt_options': COMMON,
    'budget_percent': a.budget,
    'training_arguments': train_args,
    'testing_arguments': test_args,
    'baseline_version': run('version-baseline', [a.baseline_tool, '--version']).decode(),
    'candidate_version': run('version-candidate', [a.candidate_tool, '--version']).decode(),
    'policies': record,
}
(out / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
print('prepared', len(record), 'variants with independent output checks', flush=True)

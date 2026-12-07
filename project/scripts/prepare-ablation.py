#!/usr/bin/env python3
"""Compare the policy with upstream alignment knobs using the same ELF/profile."""
import argparse
import json
from pathlib import Path
import subprocess

p = argparse.ArgumentParser()
p.add_argument('--experiment', type=Path, required=True)
p.add_argument('--output', type=Path, required=True)
p.add_argument('--workload', default='frontend-large')
a = p.parse_args()
a.output.mkdir(parents=True, exist_ok=False)
spec = json.loads((a.experiment / 'manifest.json').read_text())
w = next(w for w in spec['workloads'] if w['name'] == a.workload)
commands = w['commands'].copy()
original = a.experiment / (a.workload + '.original')
profile = a.experiment / (a.workload + '.fdata')
common = ['--reorder-blocks=ext-tsp', '--reorder-functions=cdsort', '--split-functions']
policies = [
    ('no-block-alignment', '/opt/bolt-baseline/bin/llvm-bolt', []),
    ('upstream-align8', '/opt/bolt-baseline/bin/llvm-bolt', ['--align-blocks', '--block-alignment=8']),
    ('upstream-threshold3200', '/opt/bolt-baseline/bin/llvm-bolt', ['--align-blocks', '--align-blocks-threshold=3200']),
    ('budget1', '/opt/bolt/bin/llvm-bolt', ['--align-blocks', '--align-blocks-budget-percent=1']),
    ('budget5', '/opt/bolt/bin/llvm-bolt', ['--align-blocks', '--align-blocks-budget-percent=5']),
]
expected = subprocess.run(w['commands']['original'], capture_output=True,
                          check=True, timeout=120).stdout
record = []
for name, tool, flags in policies:
    binary = a.output / (a.workload + '.' + name)
    command = [tool, str(original), '--data', str(profile), '-o', str(binary), *common, *flags]
    result = subprocess.run(command, capture_output=True, check=True, timeout=900)
    (a.output / (name + '.log')).write_bytes(result.stdout + result.stderr)
    test_command = [str(binary), *w['commands']['original'][1:]]
    if subprocess.run(test_command, capture_output=True, check=True, timeout=120).stdout != expected:
        raise ValueError('ablation correctness mismatch: ' + name)
    commands[name] = test_command
    size = subprocess.run(['size', '-A', str(binary)], capture_output=True,
                          check=True, timeout=30).stdout.decode()
    (a.output / (name + '-sections.log')).write_text(size)
    record.append({'policy': name, 'command': command,
                   'text_bytes': sum(int(l.split()[1]) for l in size.splitlines()
                                     if l.split() and l.split()[0].startswith('.text'))})
manifest = {'workloads': [{'name': a.workload, 'commands': commands}]}
(a.output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
(a.output / 'policies.json').write_text(json.dumps(record, indent=2) + '\n')
print('Ablation variants prepared and output-checked', flush=True)

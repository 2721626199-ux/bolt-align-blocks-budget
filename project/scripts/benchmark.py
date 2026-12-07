#!/usr/bin/env python3
"""Measure three manifest-defined variants, preserving raw observations."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import resource
import statistics
import subprocess
import time

p = argparse.ArgumentParser()
p.add_argument('manifest', type=Path)
p.add_argument('--output', type=Path, required=True)
p.add_argument('--repeats', type=int, default=15)
p.add_argument('--cpu', type=int)
p.add_argument('--timeout', type=float, default=120,
               help='maximum seconds per workload execution')
p.add_argument('--with-placebo', action='store_true',
               help='measure the identical baseline under a second label to assess noise')
a = p.parse_args()
if a.timeout <= 0:
    p.error('--timeout must be positive')
if a.cpu is not None:
    if not hasattr(os, 'sched_setaffinity'):
        p.error('--cpu requires Linux CPU affinity support')
    if a.cpu not in os.sched_getaffinity(0):
        p.error('requested CPU is outside the allowed affinity mask')
    os.sched_setaffinity(0, {a.cpu})
if a.repeats < 15:
    p.error('at least 15 measured repeats are required')
spec = json.loads(a.manifest.read_text())
a.output.mkdir(parents=True, exist_ok=True)
rng = random.Random(20261117)
summary = {'environment': platform.platform(), 'cpu_affinity': a.cpu,
           'manifest_sha256': hashlib.sha256(a.manifest.read_bytes()).hexdigest(),
           'repeats': a.repeats, 'placebo_control': a.with_placebo, 'workloads': []}
variants = ['original', 'baseline', 'candidate']

def execute(command, cwd):
    # Child processes inherit this process's explicitly selected Linux affinity.
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    begin = time.perf_counter_ns()
    result = subprocess.run(command, cwd=cwd, capture_output=True, check=True,
                            timeout=a.timeout)
    elapsed = (time.perf_counter_ns() - begin) / 1e9
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu_seconds = ((after.ru_utime - before.ru_utime) +
                   (after.ru_stime - before.ru_stime))
    return elapsed, hashlib.sha256(result.stdout).hexdigest(), cpu_seconds

with (a.output / 'runs.jsonl').open('w') as raw:
    for workload in spec['workloads']:
        commands = dict(workload['commands'])
        variants = list(commands)
        if not {'original', 'baseline', 'candidate'}.issubset(commands):
            raise ValueError('commands must contain original, baseline, candidate')
        if 'placebo' in commands:
            raise ValueError('placebo is reserved for --with-placebo')
        if any(not isinstance(c, list) or not c for c in commands.values()):
            raise ValueError('commands must be nonempty argument lists, not shell strings')
        if a.with_placebo:
            commands['placebo'] = commands['baseline']
            variants.append('placebo')
        cwd = workload.get('cwd', '.')
        expected = None
        for variant in variants:
            _, digest, _ = execute(commands[variant], cwd)
            if expected is None:
                expected = digest
            if digest != expected:
                raise ValueError('warmup output mismatch: ' + workload['name'])
        times = {variant: [] for variant in variants}
        cpu_times = {variant: [] for variant in variants}
        for repeat in range(a.repeats):
            order = variants.copy()
            rng.shuffle(order)
            for variant in order:
                elapsed, digest, cpu_seconds = execute(commands[variant], cwd)
                if digest != expected:
                    raise ValueError('measured output mismatch: ' + workload['name'])
                times[variant].append(elapsed)
                cpu_times[variant].append(cpu_seconds)
                raw.write(json.dumps({'workload': workload['name'], 'repeat': repeat,
                                      'variant': variant, 'seconds': elapsed,
                                      'cpu_seconds': cpu_seconds,
                                      'stdout_sha256': digest}) + '\n')
                raw.flush()
        ratios = [b / c for b, c in zip(times['baseline'], times['candidate'])]
        boot = sorted(statistics.median(rng.choices(ratios, k=len(ratios)))
                      for _ in range(5000))
        entry = {'name': workload['name'], 'median_seconds':
                 {k: statistics.median(v) for k, v in times.items()},
                 'paired_median_speedup': statistics.median(ratios),
                 'bootstrap_95_percent_interval': [boot[125], boot[4874]],
                 'min_max_seconds': {k: [min(v), max(v)] for k, v in times.items()}}
        entry['median_cpu_seconds'] = {k: statistics.median(v) for k, v in cpu_times.items()}
        entry['additional_variant_comparisons'] = {}
        for variant in variants:
            if variant in ['original', 'baseline', 'candidate', 'placebo']:
                continue
            other_ratios = [b / c for b, c in zip(times['baseline'], times[variant])]
            other_boot = sorted(statistics.median(rng.choices(other_ratios, k=len(other_ratios)))
                                for _ in range(5000))
            entry['additional_variant_comparisons'][variant] = {
                'paired_median_speedup': statistics.median(other_ratios),
                'bootstrap_95_percent_interval': [other_boot[125], other_boot[4874]]}
        if a.with_placebo:
            placebo = [b / c for b, c in zip(times['baseline'], times['placebo'])]
            placebo_boot = sorted(statistics.median(rng.choices(placebo, k=len(placebo)))
                                  for _ in range(5000))
            entry['placebo_speedup'] = statistics.median(placebo)
            entry['placebo_95_percent_interval'] = [placebo_boot[125], placebo_boot[4874]]
        summary['workloads'].append(entry)
        (a.output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps(summary, indent=2))

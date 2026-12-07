#!/usr/bin/env python3
"""Build real-library workloads, collect profiles and produce paired variants."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import tarfile
import zipfile
from elf_utils import executable_image

ROOT = Path(__file__).resolve().parent.parent
p = argparse.ArgumentParser()
p.add_argument('--output', type=Path, default=ROOT / 'results/linux-experiment')
p.add_argument('--budget', type=int, default=2)
a = p.parse_args()
if platform.system() != 'Linux':
    p.error('actual Linux execution is required')
out = a.output.resolve()
out.mkdir(parents=True, exist_ok=True)
vendor = ROOT / 'workloads/vendor'
archives = {
    'sqlite-amalgamation-3540100.zip': '0a9c8e34352dad46006aa82836d5383bff9dc6bc9ce5a60553c05aa30e6ad1f9',
    'zstd-1.5.7.tar.gz': '37d7284556b20954e56e1ca85b80226768902e2edabd3b649e9e72c0c9012ee3',
}
sources = out / 'sources'
sources.mkdir(exist_ok=True)
for name, digest in archives.items():
    archive = vendor / name
    if hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
        raise ValueError('source checksum mismatch: ' + name)
    if name.endswith('.zip'):
        with zipfile.ZipFile(archive) as z:
            z.extractall(sources)
    else:
        with tarfile.open(archive) as t:
            t.extractall(sources, filter='data')

def run(name, command):
    result = subprocess.run([str(x) for x in command], capture_output=True, timeout=900)
    (out / (name + '.log')).write_bytes(result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError(f'{name} failed: see {out / (name + ".log")}')
    return result.stdout

cc = ['clang', '-O2', '-g', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
      '-fuse-ld=lld', '-Wl,--emit-relocs']
sqlite = sources / 'sqlite-amalgamation-3540100'
zstd = sources / 'zstd-1.5.7/lib'
workloads = [
    ('sqlite', cc + ['-DSQLITE_THREADSAFE=0', '-I', sqlite,
                    ROOT / 'workloads/sqlite-driver.c', sqlite / 'sqlite3.c', '-ldl', '-lm'],
     ['8', '17'], ['150', '43']),
    ('zstd', cc + ['-DZSTD_DISABLE_ASM', '-I', zstd, ROOT / 'workloads/zstd-driver.c'] +
     sorted(zstd.glob('common/*.c')) + sorted(zstd.glob('compress/*.c')) +
     sorted(zstd.glob('decompress/*.c')) + ['-pthread'], ['4', '17'], ['80', '43']),
    ('memory-control', cc + [ROOT / 'workloads/memory-control.c'], ['1'], ['4']),
    ('frontend-large', ['clang++', *cc[1:], '-std=c++17', '-fno-unroll-loops',
                        ROOT / 'workloads/frontend-pressure.cpp'],
     ['500', '24', 'large', '17'], ['16000', '40', 'large', '43']),
    ('frontend-small', ['clang++', *cc[1:], '-std=c++17', '-fno-unroll-loops',
                        ROOT / 'workloads/frontend-pressure.cpp'],
     ['500', '24', 'small', '17'], ['96000', '40', 'small', '43']),
]
base = '/opt/bolt-baseline/bin/llvm-bolt'
candidate = '/opt/bolt/bin/llvm-bolt'
common = ['--reorder-blocks=ext-tsp', '--reorder-functions=cdsort',
          '--split-functions', '--align-blocks']
manifest = {'workloads': []}
metadata = {'platform': platform.platform(), 'cpu_count': os.cpu_count(),
            'patch_sha256': hashlib.sha256((ROOT / 'patches/bolt-optimization.patch').read_bytes()).hexdigest(),
            'minimum_hot_function_bytes': 16384,
            'sources_sha256': archives, 'budget_percent': a.budget,
            'public_bolt_options': common,
            'baseline_version': run('baseline-version', [base, '--version']).decode(),
            'candidate_version': run('candidate-version', [candidate, '--version']).decode(),
            'workloads': []}
for name, compile_cmd, train_args, test_args in workloads:
    original = out / (name + '.original')
    instrumented = out / (name + '.instrumented')
    profile = out / (name + '.fdata')
    run(name + '-compile', compile_cmd + ['-o', original])
    run(name + '-instrument', [base, original, '-o', instrumented, '--instrument',
                              '--instrumentation-file=' + str(profile),
                              '--instrumentation-binpath=' + str(instrumented)])
    # A new output directory should be used for each preparation run; never
    # silently accumulate an earlier profile under the same filename.
    if profile.exists():
        raise ValueError('profile already exists; use a fresh --output directory')
    train_expected = run(name + '-train-original', [original, *train_args])
    if run(name + '-train', [instrumented, *train_args]) != train_expected:
        raise ValueError('instrumented training output mismatch: ' + name)
    if not profile.exists() or not profile.stat().st_size:
        raise RuntimeError('instrumentation did not produce profile: ' + name)
    profile.chmod(0o644)
    baseline_binary = out / (name + '.baseline')
    candidate_binary = out / (name + '.candidate')
    run(name + '-baseline', [base, original, '--data', profile, '-o', baseline_binary, *common])
    run(name + '-candidate', [candidate, original, '--data', profile, '-o', candidate_binary,
                             *common, '--align-blocks-budget-percent=' + str(a.budget)])
    # Before measuring anything, verify output on independent test input.
    expected = run(name + '-original-output', [original, *test_args])
    for variant, binary in [('baseline', baseline_binary), ('candidate', candidate_binary)]:
        if run(name + '-' + variant + '-output', [binary, *test_args]) != expected:
            raise ValueError('correctness mismatch: ' + name + '/' + variant)
    commands = {'original': [str(original), *test_args],
                'baseline': [str(baseline_binary), *test_args],
                'candidate': [str(candidate_binary), *test_args]}
    manifest['workloads'].append({'name': name, 'commands': commands})
    sizes = {}
    for variant, binary in [('original', original), ('baseline', baseline_binary),
                            ('candidate', candidate_binary)]:
        run(name + '-' + variant + '-sections', ['size', '-A', binary])
        sizes[variant] = {'file_bytes': binary.stat().st_size,
                          'sha256': hashlib.sha256(binary.read_bytes()).hexdigest()}
    metadata['workloads'].append({'name': name,
        'compile_command': [str(x) for x in compile_cmd], 'training_arguments': train_args,
        'testing_arguments': test_args, 'binaries': sizes,
        'executable_sections_identical_to_baseline':
            executable_image(baseline_binary) == executable_image(candidate_binary)})
    if name in ['memory-control', 'frontend-small']:
        if not metadata['workloads'][-1]['executable_sections_identical_to_baseline']:
            raise ValueError('nonqualifying control did not preserve upstream code: ' + name)
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (out / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
    print('prepared and correctness-checked:', name, flush=True)

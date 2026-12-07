#!/usr/bin/env python3
"""Validate the actual packaged binaries before accepting a submitted image."""
import hashlib
import json
from pathlib import Path
import subprocess

prepared = Path('/project/prepared')
meta = json.loads((prepared / 'metadata.json').read_text())
for workload in meta['workloads']:
    expected = None
    for variant in ['original', 'baseline', 'candidate']:
        binary = prepared / (workload['name'] + '.' + variant)
        digest = hashlib.sha256(binary.read_bytes()).hexdigest()
        if digest != workload['binaries'][variant]['sha256']:
            raise ValueError('packaged binary checksum mismatch: ' + str(binary))
        result = subprocess.run([str(binary), *workload['testing_arguments']],
                                check=True, capture_output=True, timeout=120)
        if expected is None:
            expected = result.stdout
        if result.stdout != expected:
            raise ValueError('packaged correctness mismatch: ' + str(binary))
    print(workload['name'] + ': three packaged binaries verified', flush=True)
print('Packaged workload checks passed. Raw experiment evidence: /project/evidence', flush=True)

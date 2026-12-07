#!/usr/bin/env python3
"""Package measured binaries, an executable Docker image and a verified report."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent.parent
p = argparse.ArgumentParser()
p.add_argument('--state', type=Path, default=ROOT / 'build/linux-pipeline-state.json')
p.add_argument('--report', type=Path, required=True)
p.add_argument('--output', type=Path, required=True)
p.add_argument('--docker-config', type=Path)
p.add_argument('--docker-host')
a = p.parse_args()
state = json.loads(a.state.read_text())
if not state.get('measurement_complete') or not a.report.is_file():
    raise ValueError('complete measured evidence and the visually verified report are required')
if state.get('patch_sha256') != hashlib.sha256((ROOT / 'patches/bolt-optimization.patch').read_bytes()).hexdigest():
    raise ValueError('source patch changed after the measured image was built')
evidence = Path(state['evidence_dir'])
experiment = Path(state['experiment_dir'])
if not json.loads((evidence / 'correctness/report.json').read_text())['runtime_execution']:
    raise ValueError('Linux execution was not verified')
docker = ['docker']
if a.docker_config: docker += ['--config', str(a.docker_config.resolve())]
if a.docker_host: docker += ['--host', a.docker_host]

def run(args, **kwargs):
    return subprocess.run(docker + args, cwd=ROOT, check=True, **kwargs)

image_id = run(['image', 'inspect', 'bolt-course:prototype', '--format', '{{.Id}}'],
               capture_output=True, text=True).stdout.strip()
if image_id != state['image_id']:
    raise ValueError('prototype image changed after experiment preparation')
a.output.mkdir(parents=True, exist_ok=True)
stage = Path(tempfile.mkdtemp(prefix='submission-context-', dir=ROOT / 'build'))
prepared = stage / 'prepared'
prepared.mkdir()
meta = json.loads((experiment / 'metadata.json').read_text())
shutil.copy2(experiment / 'metadata.json', prepared / 'metadata.json')
manifest = {'workloads': [
    {'name': w['name'], 'commands': {
        v: ['/project/prepared/' + w['name'] + '.' + v, *w['testing_arguments']]
        for v in ['original', 'baseline', 'candidate']}}
    for w in meta['workloads']]}
(prepared / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
for workload in meta['workloads']:
    for suffix in ['original', 'baseline', 'candidate', 'fdata']:
        source = experiment / (workload['name'] + '.' + suffix)
        shutil.copy2(source, prepared / source.name)
shutil.copytree(evidence, stage / 'evidence')
logs = stage / 'evidence/preparation-logs'
logs.mkdir()
for item in sorted(experiment.glob('*.log')):
    shutil.copy2(item, logs / item.name)
shutil.copy2(experiment / 'metadata.json', stage / 'evidence/experiment-metadata.json')
shutil.copy2(experiment / 'manifest.json', stage / 'evidence/original-measurement-manifest.json')
shutil.copy2(a.state, stage / 'evidence/pipeline-state.json')
for folder in ['scripts', 'docs', 'patches']:
    shutil.copytree(ROOT / folder, stage / folder,
                    ignore=shutil.ignore_patterns('__pycache__', '.DS_Store'))
shutil.copy2(ROOT / 'README.md', stage / 'README.md')
shutil.copy2(ROOT / 'docker/Dockerfile.submission', stage / 'Dockerfile')
run(['build', '--platform', 'linux/amd64', '-t', 'bolt-course:submission', str(stage)])
run(['run', '--rm', 'bolt-course:submission'])
image_path = a.output / 'docker-image.tar.gz'
with gzip.open(image_path, 'wb', compresslevel=3) as compressed:
    with subprocess.Popen(docker + ['image', 'save', 'bolt-course:submission'],
                          stdout=subprocess.PIPE) as producer:
        shutil.copyfileobj(producer.stdout, compressed, length=1024 * 1024)
        producer.stdout.close()
        if producer.wait():
            raise RuntimeError('Docker image export failed')
report_path = a.output / 'design-report.docx'
shutil.copy2(a.report, report_path)
patch_path = a.output / 'bolt-optimization.patch'
shutil.copy2(ROOT / 'patches/bolt-optimization.patch', patch_path)
source_path = a.output / 'sources-and-evidence.zip'
with zipfile.ZipFile(source_path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=3) as z:
    for name in ['README.md', '.gitignore', '.dockerignore', 'docs', 'scripts', 'docker', 'patches', 'workloads']:
        path = ROOT / name
        files = sorted(path.rglob('*')) if path.is_dir() else [path]
        for item in files:
            if item.is_file() and '__pycache__' not in item.parts and item.name != '.DS_Store':
                z.write(item, 'project/' + str(item.relative_to(ROOT)))
    for folder in [prepared, stage / 'evidence']:
        for item in sorted(folder.rglob('*')):
            if item.is_file(): z.write(item, str(item.relative_to(stage)))
    z.write(report_path, 'design-report.docx')
shutil.copy2(ROOT / 'docs/submission-instructions.md', a.output / 'README_提交说明.md')
hashes = []
for file in [image_path, source_path, report_path, patch_path, a.output / 'README_提交说明.md']:
    h = hashlib.sha256()
    with file.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''): h.update(chunk)
    hashes.append(h.hexdigest() + '  ' + file.name)
(a.output / 'SHA256SUMS').write_text('\n'.join(hashes) + '\n')
print(a.output)

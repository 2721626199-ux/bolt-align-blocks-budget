#!/usr/bin/env python3
"""Start an interruption-resistant build in a detached, named container."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
p = argparse.ArgumentParser()
p.add_argument('--docker-config', type=Path)
p.add_argument('--docker-host')
p.add_argument('--resume', action='store_true')
a = p.parse_args()
docker = ['docker']
if a.docker_config:
    docker += ['--config', str(a.docker_config.resolve())]
if a.docker_host:
    docker += ['--host', a.docker_host]

def run(args, capture=False, check=True):
    return subprocess.run(docker + args, cwd=ROOT, check=check,
                          capture_output=capture, text=True)

run(['info'], capture=True)
name = 'bolt-course-builder-249c0fc'
existing = run(['container', 'inspect', name], capture=True, check=False)
if existing.returncode == 0:
    details = json.loads(existing.stdout)[0]
    if details['Config']['Labels'].get('org.bolt-course.project') != 'yi-249c0fc':
        raise RuntimeError('container name belongs to a different project')
    print(json.dumps(details['State'], indent=2))
    if a.resume and details['State']['Status'] == 'exited' and details['State']['ExitCode'] != 0:
        run(['start', name])
        print('Resumed existing container using retained build files.')
    print('Existing build retained. Inspect with: docker logs --tail 20 ' + name)
    sys.exit(0)
run(['build', '--platform', 'linux/amd64', '--target', 'source',
     '-f', 'docker/Dockerfile', '-t', 'bolt-course:source', '.'])
run(['volume', 'create', 'bolt-course-build-249c0fc'])
result = run(['run', '--detach', '--name', name,
              '--label', 'org.bolt-course.project=yi-249c0fc',
              '--mount', 'type=volume,source=bolt-course-build-249c0fc,target=/build/llvm',
              '--mount', 'type=bind,source=' + str(ROOT) + ',target=/task,readonly',
              'bolt-course:source', 'bash', '/task/scripts/build-linux-tools.sh'], capture=True)
print(result.stdout.strip())
print('Build runs independently of this terminal. Logs: docker logs --tail 20 ' + name)

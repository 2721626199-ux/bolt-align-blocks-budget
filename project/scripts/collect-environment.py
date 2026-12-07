#!/usr/bin/env python3
"""Record available hardware evidence; never substitute zero for missing PMU."""
import json
from pathlib import Path
import platform
import subprocess
import sys

def command(args):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=15)
        return {'exit_code': r.returncode, 'stdout': r.stdout, 'stderr': r.stderr}
    except (OSError, subprocess.TimeoutExpired) as e:
        return {'unavailable': str(e)}

events = Path('/sys/bus/event_source/devices')
paranoid = Path('/proc/sys/kernel/perf_event_paranoid')
linuxkit = 'linuxkit' in platform.release().lower()
cpuinfo = Path('/proc/cpuinfo')
cpu_model = next((line.split(':', 1)[1].strip()
                  for line in cpuinfo.read_text().splitlines() if line.startswith('model name')),
                 None) if cpuinfo.exists() else None
data = {'platform': platform.platform(), 'machine': platform.machine(),
        'cpu_model': cpu_model,
        'cpu': command(['lscpu']), 'compiler': command(['clang', '--version']),
        'baseline': command(['/opt/bolt-baseline/bin/llvm-bolt', '--version']),
        'candidate': command(['/opt/bolt/bin/llvm-bolt', '--version']),
        'pmu_event_sources': sorted(p.name for p in events.iterdir()) if events.exists() else None,
        'perf_event_paranoid': paranoid.read_text().strip() if paranoid.exists() else None,
        'docker_desktop_linuxkit_detected': linuxkit,
        'interpretation': ('Timing evidence is specific to the Docker Desktop Linux VM. '
                           if linuxkit else 'Virtualization has not been established by this probe. ')
                          + 'Missing hardware events are not zero-valued measurements.'}
dest = Path(sys.argv[1])
dest.parent.mkdir(parents=True, exist_ok=True)
dest.write_text(json.dumps(data, indent=2) + '\n')
print(dest)

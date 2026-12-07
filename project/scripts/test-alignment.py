#!/usr/bin/env python3
"""Check ELF rewriting; Linux also executes each successful output."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess
from elf_utils import executable_image
import sys

ROOT = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser()
parser.add_argument('--tools', type=Path, default=ROOT / 'build/release/bin')
parser.add_argument('--baseline', type=Path, default=ROOT / 'build/baseline/bin/llvm-bolt')
parser.add_argument('--output', type=Path, default=ROOT / 'results/correctness')
args = parser.parse_args()
args.tools = args.tools.resolve()
args.output.mkdir(parents=True, exist_ok=True)

def run(command, expected=0):
    result = subprocess.run([str(v) for v in command], text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
    if result.returncode != expected:
        raise AssertionError(str(command) + '\n' + result.stdout)
    return result.stdout

fixture = ROOT / 'workloads/alignment-fixture.s'
obj = args.output / 'fixture.o'
exe = args.output / 'fixture.exe'
profile = args.output / 'fixture.fdata'
run([args.tools / 'llvm-mc', '-filetype=obj', '-triple=x86_64-linux', fixture, '-o', obj])
run([args.tools / 'ld.lld', obj, '-o', exe, '-q'])
run([sys.executable, ROOT / 'third_party/llvm-project/bolt/test/link_fdata.py',
     fixture, obj, profile, '--nmtool', args.tools / 'llvm-nm'])
checks = []
common = ['--align-blocks', '--align-functions=1', '--reorder-blocks=none', '--lite=0']

def code_image(path):
    # .note.bolt_info records invocation paths/options and is expected to differ.
    return executable_image(path)


def rewrite(name, extra=(), prof=True, baseline=False, expected=0, size_guard=0):
    output = args.output / (name + '.exe')
    tool = args.baseline if baseline else args.tools / 'llvm-bolt'
    cmd = [tool, exe, '-o', output, *common, *extra]
    if not baseline and size_guard is not None:
        cmd += ['--align-blocks-budget-min-function-size=' + str(size_guard)]
    if prof:
        cmd += ['--data', profile]
    log = run(cmd, expected=expected)
    (args.output / (name + '.log')).write_text(log)
    if expected == 0 and platform.system() == 'Linux':
        run([output])
    return output, log

base, _ = rewrite('baseline', baseline=True)
off, _ = rewrite('disabled', ['--align-blocks-budget-percent=0'])
assert code_image(base) == code_image(off), 'disabled option changed executable code'
checks.append('disabled option preserves upstream executable section bytes and addresses')
guarded, guard_log = rewrite('size-guard-default', ['--align-blocks-budget-percent=1'],
                             size_guard=None)
assert code_image(guarded) == code_image(base), 'small-function fallback changed code'
assert 'candidates=0 selected=0 reserved-bytes=0' in guard_log
checks.append('default small-function fallback preserves upstream executable sections')
forced, _ = rewrite('size-guard-forced', ['--align-blocks-budget-percent=100'],
                    size_guard=4294967295)
assert code_image(forced) == code_image(base)
checks.append('explicit high function-size guard preserves upstream executable sections')
small, small_log = rewrite('budget-small', ['--align-blocks-budget-percent=1'])
large, large_log = rewrite('budget-large', ['--align-blocks-budget-percent=100'])
assert 'selected=0 reserved-bytes=0' in small_log, small_log
match = re.search(r'candidates=(\d+) selected=(\d+) reserved-bytes=(\d+)', large_log)
assert match and int(match[2]) > 0, large_log
assert int(match[3]) <= 15 * int(match[2]), large_log
checks += ['insufficient budget skips candidates', 'sufficient budget selects hot target']
ranked, rank_log = rewrite('budget-priority', ['--align-blocks-budget-percent=25',
                                             '--print-finalized', '--print-only=hot_loop'])
assert 'candidates=2 selected=1 reserved-bytes=2' in rank_log
assert re.search(r'align : 1\)\n  Secondary Entry Point: loop_body', rank_log)
assert re.search(r'align : 16\)\n  Secondary Entry Point: loop_branch', rank_log)
checks.append('competing candidates prefer taken entries per reserved byte over layout order')
no_profile, _ = rewrite('no-profile', ['--align-blocks-budget-percent=100'], prof=False)
no_profile_base, _ = rewrite('no-profile-baseline', prof=False, baseline=True)
assert code_image(no_profile) == code_image(no_profile_base)
checks.append('absent profile preserves upstream output')
rewrite('invalid-percent', ['--align-blocks-budget-percent=101'], expected=1)
rewrite('missing-enable', ['--align-blocks=0', '--align-blocks-budget-percent=10'], expected=1)
rewrite('preserve-conflict', ['--preserve-blocks-alignment', '--align-blocks-budget-percent=10'], expected=1)
checks.append('invalid and incompatible options fail explicitly')
again, _ = rewrite('repeat', ['--align-blocks-budget-percent=100'])
assert code_image(again) == code_image(large)
checks.append('repeated output is deterministic')
single, _ = rewrite('single-thread', ['--align-blocks-budget-percent=100', '--thread-count=1'])
parallel, _ = rewrite('parallel', ['--align-blocks-budget-percent=100', '--thread-count=4'])
assert code_image(single) == code_image(parallel)
checks.append('single-thread and parallel executable sections are identical')
for label, skip_option in [('minimum-size', '--align-blocks-min-size=100000'),
                           ('cold-threshold', '--align-blocks-threshold=2147483647')]:
    skipped, log = rewrite(label, [skip_option, '--align-blocks-budget-percent=100'])
    golden, _ = rewrite(label + '-baseline', [skip_option], baseline=True)
    assert 'candidates=0 selected=0 reserved-bytes=0' in log, log
    assert code_image(skipped) == code_image(golden)
    checks.append(label + ' skips alignment and preserves upstream code')
nonreloc, _ = rewrite('nonreloc', ['--relocs=0', '--align-blocks-budget-percent=100'])
nonreloc_base, _ = rewrite('nonreloc-baseline', ['--relocs=0'], baseline=True)
assert code_image(nonreloc) == code_image(nonreloc_base)
checks.append('non-relocation mode preserves upstream executable sections')
report = {'platform': platform.platform(), 'checks': checks,
          'runtime_execution': platform.system() == 'Linux',
          'rewritten_fixture_sha256': hashlib.sha256(large.read_bytes()).hexdigest(),
          'candidate_tool_sha256': hashlib.sha256((args.tools / 'llvm-bolt').read_bytes()).hexdigest(),
          'baseline_tool_sha256': hashlib.sha256(args.baseline.read_bytes()).hexdigest()}
(args.output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))

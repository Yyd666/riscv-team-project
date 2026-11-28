"""Upstream-equivalence regressions, separate from registered external measurements."""
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import time
import unittest

from backend.app.execution import ProcessRunner
from backend.app.execution_types import ExecutionContext

ROOT = Path(__file__).resolve().parents[2]
ADAPTED = ROOT / 'evaluation/external/programs/siphash/main.c'
UPSTREAM = ROOT / 'evaluation/external/upstream/siphash/siphash.c'


def body(source, signature):
    start = source.index('{', source.index(signature))
    depth = 0
    for end in range(start, len(source)):
        depth += (source[end] == '{') - (source[end] == '}')
        if depth == 0:
            return source[start:end + 1]
    raise ValueError('Unclosed C function')


class ExternalSipHashTests(unittest.TestCase):
    def test_kernel_retains_complete_upstream_function_body(self):
        def tokens(source):
            source = re.sub(r'/\*.*?\*/|//[^\n]*', '', source, flags=re.S)
            return re.findall(r'[A-Za-z_]\w*|\d+|[^\s]', source)
        self.assertEqual(tokens(body(ADAPTED.read_text(encoding='utf-8'), 'int kernel(')),
                         tokens(body(UPSTREAM.read_text(encoding='utf-8'), 'int siphash(')))

    @unittest.skipUnless(sys.platform == 'linux'
                         and shutil.which('riscv64-linux-gnu-gcc', path='/usr/bin:/bin')
                         and shutil.which('qemu-riscv64', path='/usr/bin:/bin'),
                         'Requires Linux RISC-V compiler and QEMU')
    def test_real_riscv_8_and_16_byte_outputs_match_upstream(self):
        # This is an API regression, not extra registered corpus cases or sample counts.
        source = '''
#define main eval02_registered_main
#include ADAPTED_PATH
#undef main
#define siphash reference_siphash
#include UPSTREAM_PATH
#undef siphash
int main(void) {
    static const size_t sizes[] = {0, 1, 4, 7, 8, 31, 32, 255, 256};
    uint8_t input[256], key[16], actual[32], expected[32];
    for (size_t i=0; i<sizeof(input); ++i) input[i]=(uint8_t)i;
    for (size_t i=0; i<sizeof(key); ++i) key[i]=(uint8_t)i;
    for (size_t i=0; i<sizeof(sizes)/sizeof(sizes[0]); ++i) {
        for (size_t width=8; width<=16; width+=8) {
            for (size_t j=0; j<sizeof(actual); ++j) actual[j]=expected[j]=0xa5;
            if (kernel(input, sizes[i], key, actual, width) !=
                reference_siphash(input, sizes[i], key, expected, width)) return 1;
            for (size_t j=0; j<sizeof(actual); ++j) {
                if (actual[j] != expected[j]) {
                    fprintf(stderr, "mismatch length=%zu width=%zu byte=%zu\\n", sizes[i], width, j);
                    return 2;
                }
            }
        }
    }
    puts("PASS: 18 SipHash API comparisons (8/16 bytes), including output guards");
    return 0;
}
'''.replace('ADAPTED_PATH', json.dumps(ADAPTED.as_posix())).replace(
            'UPSTREAM_PATH', json.dumps(UPSTREAM.as_posix()))
        baseline = json.loads((ROOT / 'config/baseline.json').read_bytes())
        with tempfile.TemporaryDirectory(prefix='eval02-siphash-api-') as temporary:
            workspace = Path(temporary).resolve()
            context = ExecutionContext(workspace, time.monotonic() + 120)
            runner = ProcessRunner(context)
            c_file, elf = workspace / 'check.c', workspace / 'check.elf'
            c_file.write_text(source, encoding='utf-8')
            compiler = shutil.which('riscv64-linux-gnu-gcc', path='/usr/bin:/bin')
            qemu = shutil.which('qemu-riscv64', path='/usr/bin:/bin')
            compilation = runner.run([compiler, *baseline['common_compile_flags'], '-O2',
                                      str(c_file), '-o', str(elf)], cwd=workspace,
                                     timeout_s=20, max_output_bytes=1048576)
            (workspace / 'compile.stdout').write_bytes(compilation.stdout)
            (workspace / 'compile.stderr').write_bytes(compilation.stderr)
            self.assertEqual((compilation.status, compilation.exit_code), ('completed', 0),
                             compilation.stderr.decode('utf-8', errors='replace'))
            execution = runner.run([qemu, '-cpu', baseline['target']['qemu_cpu'], str(elf)],
                                   cwd=workspace, timeout_s=3, max_output_bytes=1048576)
            (workspace / 'run.stdout').write_bytes(execution.stdout)
            (workspace / 'run.stderr').write_bytes(execution.stderr)
            self.assertEqual((execution.status, execution.exit_code), ('completed', 0),
                             execution.stderr.decode('utf-8', errors='replace'))
            self.assertIn(b'18 SipHash API comparisons', execution.stdout)


if __name__ == '__main__':
    unittest.main()

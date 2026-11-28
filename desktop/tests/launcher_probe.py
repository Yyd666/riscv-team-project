"""Windows launcher regression with controlled executable aliases, no package install."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
ALIAS_SOURCE = r'''
using System;
using System.IO;
class AliasProbe {
    static int Main(string[] args) {
        string name = Path.GetFileNameWithoutExtension(Environment.GetCommandLineArgs()[0]);
        string marker = Environment.GetEnvironmentVariable("OPTIPILOT_TEST_ALIAS_LOG");
        if (name == "python") {
            File.AppendAllText(marker, "unusable-python\n");
            return 9009;
        }
        if (Array.IndexOf(args, "-c") >= 0) {
            File.AppendAllText(marker, "py-version-probe\n");
            return 0;
        }
        foreach (string arg in args) {
            if (arg.EndsWith("bootstrap.py")) {
                File.AppendAllText(marker, "py-bootstrap-launch\n");
                return 0;
            }
        }
        return 7;
    }
}
'''


def main():
    if sys.platform != 'win32':
        raise RuntimeError('This regression requires Windows')
    compiler = Path(os.environ['WINDIR']) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    if not compiler.is_file():
        raise RuntimeError('The Windows regression requires the .NET Framework C# compiler')
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        source = folder / 'AliasProbe.cs'
        source.write_text(ALIAS_SOURCE, encoding='utf-8')
        python = folder / 'python.exe'
        compiled = subprocess.run([str(compiler), '/nologo', '/target:exe',
            '/out:' + str(python), str(source)], capture_output=True, timeout=30)
        if compiled.returncode:
            raise RuntimeError(compiled.stdout.decode(errors='replace'))
        shutil.copyfile(python, folder / 'py.exe')
        for launcher in ('Start-Desktop.cmd', '启动桌面版.cmd'):
            marker = folder / 'calls.txt'
            marker.write_text('', encoding='utf-8')
            env = dict(os.environ, PATH=str(folder) + os.pathsep + os.environ['PATH'],
                       OPTIPILOT_TEST_ALIAS_LOG=str(marker), CI='true')
            result = subprocess.run([os.environ['COMSPEC'], '/d', '/c',
                str(ROOT / launcher), '--smoke'], cwd=ROOT, env=env,
                capture_output=True, timeout=15)
            calls = marker.read_text(encoding='utf-8').splitlines()
            if result.returncode or calls != ['unusable-python', 'py-version-probe', 'py-bootstrap-launch']:
                raise RuntimeError(f'{launcher}: code={result.returncode}, calls={calls}, '
                                   f'stderr={result.stderr.decode(errors="replace")}')
    print('PASS: both launchers reject an unusable python.exe and fall back to py -3')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

#!/usr/bin/env python3
"""
funnyc — компилятор Funny -> JVM

  funnyc.py compile prog.funny [-o DIR] [--no-assemble] [--runtime-asserts] [--ret array|record] [--passes ...]
  funnyc.py run     prog.funny FUNC ARG... [те же флаги]     # компиляция + запуск на JVM
  funnyc.py ir      prog.funny [опции funny_ir]               # TAC-IR / CFG / оптимизации

"""
import argparse
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

JAVA_NOISE = '!'


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def module_name(path, override=None):
    name = override or os.path.splitext(os.path.basename(path))[0]
    name = re.sub(r'\W', '_', name)
    return name if not name[0].isdigit() else 'M' + name


def report_errors(path, errors):
    for d in errors:
        print(f'{path}:{d}', file=sys.stderr)


def parse_passes(s):
    return () if s in ('', 'none') else tuple(p for p in s.split(',') if p)


def runtime_jar():
    """Официальный funny-runtime.jar: $FUNNY_RUNTIME_JAR, затем каталог проекта, затем lib/."""
    for j in (os.environ.get('FUNNY_RUNTIME_JAR'), os.path.join(HERE, 'funny-runtime.jar'),
              os.path.join(HERE, 'lib', 'funny-runtime.jar')):
        if j and os.path.exists(j):
            return j
    return None


def ensure_runtime(outdir, array_cls='ImmutableIntArray'):
    """Кладёт в outdir классы рантайма: ImmutableIntArray берётся ТОЛЬКО из funny-runtime.jar, FunnyRunner собирается."""
    jar = runtime_jar()
    if jar is None:
        print('не найден funny-runtime.jar (положите его в каталог проекта или задайте FUNNY_RUNTIME_JAR)',
              file=sys.stderr)
        return False
    build = os.path.join(HERE, 'runtime', 'build')
    runner = os.path.join(build, 'FunnyRunner.class')
    src = os.path.join(HERE, 'runtime', 'FunnyRunner.java')
    if not os.path.exists(runner) or os.path.getmtime(runner) < os.path.getmtime(src):
        script = os.path.join(HERE, 'runtime', 'build_runtime.sh')
        r = subprocess.run(['sh', script, build], capture_output=True, text=True)
        if r.returncode != 0:
            print('не удалось собрать рантайм (нужен JDK):\n' + r.stderr, file=sys.stderr)
            return False
    shutil.copy(runner, outdir)
    with zipfile.ZipFile(jar) as z:
        for name in z.namelist():
            if name.endswith('.class'):
                z.extract(name, outdir)
    return True


def jasmin_cmd():
    cmd = os.environ.get('FUNNY_JASMIN_CMD')
    if cmd:
        return shlex.split(cmd)
    jars = [os.environ.get('JASMIN_JAR'), os.path.join(HERE, 'jasmin.jar'), os.path.join(HERE, 'lib', 'jasmin.jar'),
            'jasmin.jar']
    for j in jars:
        if j and os.path.exists(j) and shutil.which('java'):
            return ['java', '-jar', j]
    return ['jasmin'] if shutil.which('jasmin') else None


NO_JASMIN = ('Jasmin не найден')


def assemble(outdir, jfiles):
    cmd = jasmin_cmd()
    if cmd is None:
        return False, NO_JASMIN
    p = subprocess.run(cmd + ['-d', outdir] + [os.path.join(outdir, f) for f in jfiles],
                       capture_output=True, text=True)
    msg = '\n'.join(l for l in (p.stdout + p.stderr).splitlines() if JAVA_NOISE not in l)
    return p.returncode == 0, msg


def do_compile(args, outdir):
    from funny_jvm import compile_module
    text = read(args.file)
    mod = module_name(args.file, args.class_name)
    files, errors = compile_module(text, mod, parse_passes(args.passes), args.runtime_asserts,
                                   args.ret, args.array_class)
    if errors:
        report_errors(args.file, errors)
        return None
    os.makedirs(outdir, exist_ok=True)
    for n, b in files.items():
        with open(os.path.join(outdir, n), 'w', encoding='utf-8') as f:
            f.write(b)
    return mod, sorted(files)


def cmd_compile(args):
    outdir = args.o or os.path.splitext(args.file)[0] + '.out'
    out = do_compile(args, outdir)
    if out is None:
        return 1
    mod, jfiles = out
    print(f'{args.file}: сгенерировано -> {", ".join(jfiles)}')
    if args.no_assemble:
        return 0
    ok, msg = assemble(outdir, jfiles)
    if not ok:
        print(msg, file=sys.stderr)
        return 0 if jasmin_cmd() is None else 3
    if not args.no_runtime and not ensure_runtime(outdir):
        return 3
    print(f'Jasmin: .class собраны в {outdir}')
    return 0


def run_java(outdir, mod, func, fargs, array_cls='ImmutableIntArray'):
    cmd = ['java', f'-Dfunny.array={array_cls}', '-cp', outdir, 'FunnyRunner', mod, func, *fargs]
    p = subprocess.run(cmd, capture_output=True, text=True)
    err = '\n'.join(l for l in p.stderr.splitlines() if JAVA_NOISE not in l)
    return p.returncode, p.stdout.strip(), err


def cmd_run(args):
    outdir = args.o or tempfile.mkdtemp(prefix='funnyc_')
    out = do_compile(args, outdir)
    if out is None:
        return 1
    ok, msg = assemble(outdir, out[1])
    if not ok:
        print(msg, file=sys.stderr)
        return 3
    if not ensure_runtime(outdir, args.array_class):
        return 3
    code, stdout, err = run_java(outdir, out[0], args.func, args.args, args.array_class)
    print(stdout)
    if err:
        print(err, file=sys.stderr)
    return code


def cmd_ir(args):
    import funny_ir
    return funny_ir.main(args.rest) or 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog='funnyc', description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)

    def common(p, backend=True):
        p.add_argument('file')
        p.add_argument('--passes', default='const,alg,dce', help='const,alg,cse,dce или none')
        if backend:
            p.add_argument('--runtime-asserts', action='store_true',
                           help='проверки assert/assume/requires/ensures/invariant во время выполнения')
            p.add_argument('--ret', choices=['array', 'record'], default='array',
                           help='многозначный возврат: массив или POJO-класс')
            p.add_argument('--array-class', default='ImmutableIntArray')
            p.add_argument('--class-name')
            p.add_argument('-o')

    p = sub.add_parser('compile')
    common(p)
    p.add_argument('--no-runtime', action='store_true')
    p.add_argument('--no-assemble', action='store_true', help='только записать .j, Jasmin не запускать')
    p.set_defaults(fn=cmd_compile)
    p = sub.add_parser('run')
    common(p)
    p.add_argument('func')
    p.add_argument('args', nargs='*')
    p.set_defaults(fn=cmd_run)
    p = sub.add_parser('ir')
    p.add_argument('rest', nargs=argparse.REMAINDER)
    p.set_defaults(fn=cmd_ir)

    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == '__main__':
    sys.exit(main())

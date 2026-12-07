"""Общие помощники тестов: сборка модуля на JVM, запуск, разбор .class-файла."""
import os
import shutil
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import funny_jvm            # noqa: E402
import funnyc               # noqa: E402

EX = os.path.join(HERE, 'examples')
HAVE_JAVA = shutil.which('java') is not None and funnyc.jasmin_cmd() is not None


def src(name):
    with open(os.path.join(EX, name), encoding='utf-8') as f:
        return f.read()


class Jvm:
    """Компилирует текст Funny -> .j -> .class (Jasmin) и запускает функции через FunnyRunner."""

    def __init__(self, text, name='M', **kw):
        self.dir = tempfile.mkdtemp(prefix='funny_test_')
        self.name = name
        files, errors = funny_jvm.compile_module(text, name, **kw)
        assert not errors, errors
        for n, b in files.items():
            with open(os.path.join(self.dir, n), 'w', encoding='utf-8') as f:
                f.write(b)
        ok, msg = funnyc.assemble(self.dir, sorted(files))
        assert ok, msg
        assert funnyc.ensure_runtime(self.dir)

    def run(self, func, *args):
        code, out, _ = funnyc.run_java(self.dir, self.name, func, [str(a) for a in args])
        return code, out

    def val(self, func, *args):
        code, out = self.run(func, *args)
        assert code == 0, out
        return out


def read_class(path):
    """Минимальный разбор .class: (access_flags класса, [(имя, access, дескриптор)] методов)."""
    with open(path, 'rb') as f:
        d = f.read()
    assert d[:4] == b'\xca\xfe\xba\xbe'
    n = struct.unpack('>H', d[8:10])[0]
    pos, utf = 10, {}
    i = 1
    while i < n:
        tag = d[pos]
        if tag == 1:
            ln = struct.unpack('>H', d[pos + 1:pos + 3])[0]
            utf[i] = d[pos + 3:pos + 3 + ln].decode('utf-8', 'replace')
            pos += 3 + ln
        elif tag in (3, 4, 9, 10, 11, 12, 17, 18):
            pos += 5
        elif tag in (5, 6):
            pos += 9
            i += 1
        elif tag in (7, 8, 16, 19, 20):
            pos += 3
        elif tag == 15:
            pos += 4
        else:
            raise ValueError(f'тег пула констант {tag}')
        i += 1
    acc = struct.unpack('>H', d[pos:pos + 2])[0]
    pos += 6                                   # access, this, super
    ni = struct.unpack('>H', d[pos:pos + 2])[0]
    pos += 2 + 2 * ni
    nf = struct.unpack('>H', d[pos:pos + 2])[0]
    pos += 2
    for _ in range(nf):
        na = struct.unpack('>H', d[pos + 6:pos + 8])[0]
        pos += 8
        for _ in range(na):
            pos += 6 + struct.unpack('>I', d[pos + 2:pos + 6])[0]
    nm = struct.unpack('>H', d[pos:pos + 2])[0]
    pos += 2
    methods = []
    for _ in range(nm):
        macc, name, desc, na = struct.unpack('>HHHH', d[pos:pos + 8])
        pos += 8
        for _ in range(na):
            pos += 6 + struct.unpack('>I', d[pos + 2:pos + 6])[0]
        methods.append((utf[name], macc, utf[desc]))
    return acc, methods

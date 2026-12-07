#!/usr/bin/env python3
"""
Построитель Jasmin-листинга  для JVM-кодогенерации.

"""

ACC_PUBLIC, ACC_PRIVATE, ACC_STATIC, ACC_FINAL, ACC_SUPER = 0x1, 0x2, 0x8, 0x10, 0x20

# дельты стека простых инструкций
SIMPLE = {
    'nop': 0, 'aconst_null': 1, 'iaload': -1, 'aaload': -1, 'iastore': -3, 'aastore': -3,
    'pop': -1, 'dup': 1, 'swap': 0, 'iadd': -1, 'isub': -1, 'imul': -1, 'idiv': -1, 'irem': -1,
    'ineg': 0, 'ireturn': -1, 'areturn': -1, 'return': 0, 'arraylength': 0, 'athrow': -1,
}
JUMPS = {'ifeq': -1, 'ifne': -1, 'iflt': -1, 'ifge': -1, 'ifgt': -1, 'ifle': -1,
         'if_icmpeq': -2, 'if_icmpne': -2, 'if_icmplt': -2, 'if_icmpge': -2, 'if_icmpgt': -2,
         'if_icmple': -2, 'goto': 0}
CMP_JUMP = {'==': 'if_icmpeq', '!=': 'if_icmpne', '<': 'if_icmplt',
            '>=': 'if_icmpge', '>': 'if_icmpgt', '<=': 'if_icmple'}


def desc_slots(desc):
    args, ret = desc[1:].split(')')
    n, i = 0, 0
    while i < len(args):
        while args[i] == '[':
            i += 1
        if args[i] == 'L':
            i = args.index(';', i)
        i += 1
        n += 1
    return n, 0 if ret == 'V' else 1


def _label(l):
    return ''.join(c if c.isalnum() or c == '_' else '_' for c in l)


def _string(s):
    out = []
    for ch in s:
        if ord(ch) >= 128:
            out.append('\\u%04x' % ord(ch))
        else:
            out.append({'\\': '\\\\', '"': '\\"', '\n': '\\n'}.get(ch, ch))
    return '"' + ''.join(out) + '"'


def _access(acc):
    return ' '.join(w for bit, w in ((ACC_PUBLIC, 'public'), (ACC_PRIVATE, 'private'),
                                     (ACC_STATIC, 'static'), (ACC_FINAL, 'final')) if acc & bit)


class Method:
    def __init__(self, name, desc, access):
        self.name, self.desc, self.access = name, desc, access
        self.lines = []
        self.stack = self.max_stack = 0
        nargs, _ = desc_slots(desc)
        self.max_locals = nargs + (0 if access & ACC_STATIC else 1)

    def place(self, label):
        self.lines.append(f'{_label(label)}:')

    def use_local(self, slot):
        self.max_locals = max(self.max_locals, slot + 1)

    def _push(self, d):
        self.stack += d
        self.max_stack = max(self.max_stack, self.stack)

    def _add(self, text):
        self.lines.append('    ' + text)

    def emit(self, op, arg=None, arg2=None):
        if op in SIMPLE:
            self._add(op)
            self._push(SIMPLE[op])
        elif op in ('iload', 'aload', 'istore', 'astore'):
            self.use_local(arg)
            self._add(f'{op} {arg}')
            self._push(1 if op.endswith('load') else -1)
        elif op == 'iconst':
            v = arg
            self._add('iconst_m1' if v == -1 else f'iconst_{v}' if 0 <= v <= 5 else
                      f'bipush {v}' if -128 <= v <= 127 else
                      f'sipush {v}' if -32768 <= v <= 32767 else f'ldc {v}')
            self._push(1)
        elif op == 'ldc_string':
            self._add(f'ldc {_string(arg)}')
            self._push(1)
        elif op in JUMPS:
            self._add(f'{op} {_label(arg)}')
            self._push(JUMPS[op])
        elif op in ('invokestatic', 'invokevirtual', 'invokespecial'):
            self._add(f'{op} {arg}/{arg2[0]}{arg2[1]}')
            nargs, nret = desc_slots(arg2[1])
            self._push(-(nargs + (0 if op == 'invokestatic' else 1)) + nret)
        elif op in ('getfield', 'putfield'):
            self._add(f'{op} {arg}/{arg2[0]} {arg2[1]}')
            self._push({'getfield': 0, 'putfield': -2}[op])
        elif op in ('new', 'checkcast', 'anewarray'):
            self._add(f'{op} {arg}')
            self._push(1 if op == 'new' else 0)
        elif op == 'newarray_int':
            self._add('newarray int')
        else:
            raise ValueError(f'неизвестная инструкция {op}')

    def to_jasmin(self):
        head = [f'.method {_access(self.access)} {self.name}{self.desc}',
                f'    .limit stack {self.max_stack + 1}',
                f'    .limit locals {self.max_locals}']
        return head + self.lines + ['.end method', '']


class ClassBuilder:
    def __init__(self, name, access=ACC_PUBLIC | ACC_FINAL | ACC_SUPER, super_name='java/lang/Object'):
        self.name, self.access, self.super_name = name, access, super_name
        self.methods, self.fields = [], []

    def field(self, name, desc, access=ACC_PUBLIC | ACC_FINAL):
        self.fields.append((access, name, desc))

    def method(self, name, desc, access=ACC_PUBLIC | ACC_STATIC):
        m = Method(name, desc, access)
        self.methods.append(m)
        return m

    def to_jasmin(self):
        L = [f'.class {_access(self.access & ~ACC_SUPER)} {self.name}', f'.super {self.super_name}', '']
        for acc, n, d in self.fields:
            L.append(f'.field {_access(acc)} {n} {d}')
        if self.fields:
            L.append('')
        for m in self.methods:
            L += m.to_jasmin()
        return '\n'.join(L)

#!/usr/bin/env python3
"""
Кодогенерация JVM из IR (funny_ir): IR -> Jasmin (.j) -> .class (внешний Jasmin).

"""
from jasmin_writer import (ClassBuilder, ACC_PUBLIC, ACC_FINAL, ACC_SUPER, ACC_STATIC,
                           ACC_PRIVATE, CMP_JUMP)
from funny_ir import compile_text, wrap

JV = {'int': 'I'}
INVERT = {'==': '!=', '!=': '==', '<': '>=', '>=': '<', '>': '<=', '<=': '>'}


class JvmError(Exception):
    pass


class Jvm:
    def __init__(self, module, irs, array_cls='ImmutableIntArray', ret_mode='array'):
        self.module, self.irs, self.ret_mode = module, irs, ret_mode
        self.arr = array_cls.replace('.', '/')
        self.extra = {}                      

    def d(self, t):
        return JV.get(t) or f'L{self.arr};'

    def result_class(self, f):
        return f'{self.module}${f.name}$Result'

    def ret_desc(self, f):
        ts = [t for _, t in f.returns]
        if len(ts) == 1:
            return self.d(ts[0])
        if self.ret_mode == 'record':
            return f'L{self.result_class(f)};'
        return '[I' if all(t == 'int' for t in ts) else '[Ljava/lang/Object;'

    def method_desc(self, f):
        return '(' + ''.join(self.d(t) for _, t in f.params) + ')' + self.ret_desc(f)

    def build(self):
        cf = ClassBuilder(self.module, ACC_PUBLIC | ACC_FINAL | ACC_SUPER)
        init = cf.method('<init>', '()V', ACC_PRIVATE)
        init.emit('aload', 0)
        init.emit('invokespecial', 'java/lang/Object', ('<init>', '()V'))
        init.emit('return')
        for f in self.irs.values():
            if self.ret_mode == 'record' and len(f.returns) > 1:
                self.gen_result_class(f)
            self.gen_method(cf, f)
        return {self.module + '.j': cf.to_jasmin(), **self.extra}

    def gen_result_class(self, f):
        name = self.result_class(f)
        cf = ClassBuilder(name, ACC_PUBLIC | ACC_FINAL | ACC_SUPER)
        for n, t in f.returns:
            cf.field(n, self.d(t))
        desc = '(' + ''.join(self.d(t) for _, t in f.returns) + ')V'
        c = cf.method('<init>', desc, ACC_PUBLIC)
        c.emit('aload', 0)
        c.emit('invokespecial', 'java/lang/Object', ('<init>', '()V'))
        slot = 1
        for n, t in f.returns:
            c.emit('aload', 0)
            c.emit('iload' if t != 'int[]' else 'aload', slot)
            c.emit('putfield', name, (n, self.d(t)))
            slot += 1
        c.emit('return')
        self.extra[name + '.j'] = cf.to_jasmin()

    def gen_method(self, cf, f):
        m = cf.method(f.name, self.method_desc(f), ACC_PUBLIC | ACC_STATIC)
        slots = {}
        for n, _ in f.params:
            slots[n] = len(slots)
        for n in f.types:
            if n not in slots:
                slots[n] = len(slots)
        self.f, self.m, self.slots = f, m, slots
        m.use_local(len(slots))
        pnames = {n for n, _ in f.params}
        for n, t in f.types.items():                  
            if n in pnames:
                continue
            if t == 'int[]':
                m.emit('iconst', 0)
                m.emit('newarray_int')
                m.emit('invokestatic', self.arr, ('of', f'([I)L{self.arr};'))
                m.emit('astore', slots[n])
            else:
                m.emit('iconst', 0)
                m.emit('istore', slots[n])
        code = f.code
        for k, i in enumerate(code):
            nxt = code[k + 1] if k + 1 < len(code) else None
            self.instr(i, nxt)

    def load(self, a):
        if isinstance(a, bool):
            a = int(a)
        if isinstance(a, int):
            self.m.emit('iconst', wrap(a))
        else:
            self.m.emit('aload' if self.f.types[a] == 'int[]' else 'iload', self.slots[a])

    def store(self, name):
        self.m.emit('astore' if self.f.types[name] == 'int[]' else 'istore', self.slots[name])

    def ty(self, a):
        return 'int' if isinstance(a, (int, bool)) else self.f.types[a]

    def instr(self, i, nxt): #IR-инструкцию в соответствующую последовательность JVM-инструкций.
        m, o = self.m, i.op
        lab = lambda l: f'F_{l}'
        if o == 'label':
            m.place(lab(i.aux))
        elif o == 'mov':
            self.load(i.args[0])
            self.store(i.dst)
        elif o in ('add', 'sub', 'mul', 'div'):
            self.load(i.args[0])
            self.load(i.args[1])
            m.emit({'add': 'iadd', 'sub': 'isub', 'mul': 'imul', 'div': 'idiv'}[o])
            self.store(i.dst)
        elif o == 'neg':
            self.load(i.args[0])
            m.emit('ineg')
            self.store(i.dst)
        elif o == 'alen':
            self.load(i.args[0])
            m.emit('invokevirtual', self.arr, ('length', '()I'))
            self.store(i.dst)
        elif o == 'aload':
            self.load(i.args[0])
            self.load(i.args[1])
            m.emit('invokevirtual', self.arr, ('get', '(I)I'))
            self.store(i.dst)
        elif o == 'aupd':
            for a in i.args:
                self.load(a)
            m.emit('invokevirtual', self.arr, ('with', f'(II)L{self.arr};'))
            self.store(i.dst)
        elif o == 'call':
            self.call(i)
        elif o == 'br':
            op, lt, lf = i.aux
            self.load(i.args[0])
            self.load(i.args[1])
            if nxt is not None and nxt.op == 'label' and nxt.aux == lf:
                m.emit(CMP_JUMP[op], lab(lt))
            elif nxt is not None and nxt.op == 'label' and nxt.aux == lt:
                m.emit(CMP_JUMP[INVERT[op]], lab(lf))
            else:
                m.emit(CMP_JUMP[op], lab(lt))
                m.emit('goto', lab(lf))
        elif o == 'jmp':
            if not (nxt is not None and nxt.op == 'label' and nxt.aux == i.aux):
                m.emit('goto', lab(i.aux))
        elif o == 'ret':
            self.ret(i)
        elif o == 'trap':
            m.emit('new', 'java/lang/AssertionError')
            m.emit('dup')
            m.emit('ldc_string', i.aux or 'assertion failed')
            m.emit('invokespecial', 'java/lang/AssertionError', ('<init>', '(Ljava/lang/Object;)V'))
            m.emit('athrow')
        else:
            raise JvmError(f'неизвестная IR-операция {o}')

    def call(self, i):
        m, callee = self.m, self.irs[i.aux]
        for a in i.args:
            self.load(a)
        m.emit('invokestatic', self.module, (callee.name, self.method_desc(callee)))
        rts = [t for _, t in callee.returns]
        if len(rts) == 1:
            self.store(i.dst[0])
            return
        for k, (rn, rt) in enumerate(callee.returns):
            m.emit('dup')
            if self.ret_mode == 'record':
                m.emit('getfield', self.result_class(callee), (rn, self.d(rt)))
            elif all(t == 'int' for t in rts):
                m.emit('iconst', k)
                m.emit('iaload')
            else:
                m.emit('iconst', k)
                m.emit('aaload')
                if rt == 'int':
                    m.emit('checkcast', 'java/lang/Integer')
                    m.emit('invokevirtual', 'java/lang/Integer', ('intValue', '()I'))
                else:
                    m.emit('checkcast', self.arr)
            self.store(i.dst[k])
        m.emit('pop')

    def ret(self, i):
        m, f = self.m, self.f
        names = i.args
        ts = [t for _, t in f.returns]
        if len(names) == 1:
            self.load(names[0])
            m.emit('areturn' if ts[0] == 'int[]' else 'ireturn')
        elif self.ret_mode == 'record':
            rc = self.result_class(f)
            m.emit('new', rc)
            m.emit('dup')
            for n in names:
                self.load(n)
            m.emit('invokespecial', rc, ('<init>', '(' + ''.join(self.d(t) for t in ts) + ')V'))
            m.emit('areturn')
        elif all(t == 'int' for t in ts):
            m.emit('iconst', len(names))
            m.emit('newarray_int')
            for k, n in enumerate(names):
                m.emit('dup')
                m.emit('iconst', k)
                self.load(n)
                m.emit('iastore')
            m.emit('areturn')
        else:
            m.emit('iconst', len(names))
            m.emit('anewarray', 'java/lang/Object')
            for k, (n, t) in enumerate(zip(names, ts)):
                m.emit('dup')
                m.emit('iconst', k)
                self.load(n)
                if t == 'int':
                    m.emit('invokestatic', 'java/lang/Integer', ('valueOf', '(I)Ljava/lang/Integer;'))
                m.emit('aastore')
            m.emit('areturn')


def compile_module(text, module, passes=('const', 'alg', 'dce'), runtime_asserts=False,
                   ret_mode='array', array_cls='ImmutableIntArray'):
    res, errors = compile_text(text, set(passes), asserts='all' if runtime_asserts else False)
    if errors:
        return {}, errors
    irs = {r['name']: r['ir1'] for r in res}
    return Jvm(module, irs, array_cls, ret_mode).build(), []

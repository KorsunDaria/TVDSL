#!/usr/bin/env python3
"""Финал: полная кодогенерация (кортежи, массивы, обессахаривание), CLI/рантайм, тесты программ,
ошибок и исключений JVM; бонусы: --runtime-asserts и --ret record."""

import os
import subprocess
import tempfile
import unittest

from helpers import HAVE_JAVA, HERE, Jvm, read_class, src
import funny_jvm
import funnyc

ACC_PUBLIC, ACC_STATIC, ACC_FINAL = 0x1, 0x8, 0x10
needs_jvm = unittest.skipUnless(HAVE_JAVA, 'нужны java и Jasmin')


@needs_jvm
class Arrays(unittest.TestCase):
    """Финал / 5 баллов: массивы (ImmutableIntArray) и обессахаривание обновлений; тесты минимального набора."""

    @classmethod
    def setUpClass(cls):
        cls.m = Jvm(src('growarray.funny'), 'Grow')
        cls.loops = Jvm(src('loops.funny'), 'Loops')
        cls.neg = Jvm('f(a: int[], i: int) returns b: int[] { b = a; b[i] = 1; }\n'
                      'g(a: int[], i: int) returns r: int { r = a[i]; }\n'
                      'h(i: int) returns b: int[] { b[i] = 5; }', 'Neg')

    def test_spec_example_growarray(self):                   # [42] и [42, 0, 0, 17]
        self.assertEqual(self.m.val('growarray'), '([42], [42,0,0,17])')

    def test_write_to_empty_array_and_extension(self):
        self.assertEqual(self.neg.val('h', 0), '[5]')
        self.assertEqual(self.neg.val('h', 3), '[0,0,0,5]')            # пропущенные позиции = 0
        self.assertEqual(self.m.val('newlen', '[]', 4), '5')
        self.assertEqual(self.m.val('newlen', '[1,2,3]', 1), '3')       # без роста
        self.assertEqual(self.m.val('newlen', '[1,2,3]', 6), '7')
        self.assertEqual(self.neg.val('f', '[1,2]', 4), '[1,2,0,0,1]')  # прежние элементы сохранены

    def test_update_returns_new_array_and_never_mutates_argument(self):
        m = Jvm('f(a: int[]) returns b: int[] { b = a; b[0] = 99; }\n'
                'g(a: int[]) returns r: int uses b: int[] { b = f(a); r = a[0]; }', 'Imm')
        self.assertEqual(m.val('f', '[1,2]'), '[99,2]')
        self.assertEqual(m.val('g', '[1,2]'), '1')

    def test_copy_semantics_alias_is_independent(self):
        m = Jvm('f(a: int[]) returns x: int, y: int uses b: int[] { b = a; b[0] = 7; x = a[0]; y = b[0]; }', 'Alias')
        self.assertEqual(m.val('f', '[1]'), '(1, 7)')

    def test_all_array_locals_start_empty(self):
        m = Jvm('f() returns n: int, b: int[] uses c: int[] { n = length(c) + length(b); }', 'Empty')
        self.assertEqual(m.val('f'), '(0, [])')

    def test_array_loops(self):
        self.assertEqual(self.loops.val('sumarr', '[1,2,3,4]'), '10')
        self.assertEqual(self.loops.val('sumarr', '[]'), '0')
        self.assertEqual(self.loops.val('fill', '[1,2,3]', 7), '[7,7,7]')

    def test_negative_index_write_throws(self):
        code, out = self.neg.run('f', '[1,2]', -1)
        self.assertEqual(code, 2)
        self.assertIn('ArrayIndexOutOfBoundsException', out)
        self.assertEqual(self.neg.run('h', -3)[0], 2)

    def test_read_out_of_bounds_throws(self):
        for idx in (2, 100, -1):
            code, out = self.neg.run('g', '[1,2]', idx)
            self.assertEqual(code, 2, idx)
            self.assertIn('ArrayIndexOutOfBoundsException', out)
        self.assertEqual(self.neg.run('g', '[]', 0)[0], 2)


@needs_jvm
class Programs(unittest.TestCase):
    """Финал / 5 баллов: корректные программы совпадают с эталоном; исключения JVM."""

    def test_arithmetic_and_wraparound(self):
        m = Jvm('f(a: int, b: int) returns r: int { r = a * b + a - b / 2; }\n'
                'neg(x: int) returns r: int { r = -x; }', 'Ar')
        self.assertEqual(m.val('f', 6, 7), str(6 * 7 + 6 - 3))
        self.assertEqual(m.val('f', 100000, 100000), str(((10**10 + 100000 - 50000) + 2**31) % 2**32 - 2**31))
        self.assertEqual(m.val('neg', -2147483648), '-2147483648')

    def test_division_truncates_toward_zero(self):
        m = Jvm('f(a: int, b: int) returns q: int { q = a / b; }', 'Div')
        self.assertEqual(m.val('f', -7, 2), '-3')
        self.assertEqual(m.val('f', 7, -2), '-3')
        self.assertEqual(m.val('f', -2147483648, -1), '-2147483648')   # как в JVM

    def test_division_by_zero_is_jvm_arithmetic_exception(self):
        m = Jvm('f(a: int, b: int) returns q: int { q = a / b; }', 'DivZ')
        code, out = m.run('f', 1, 0)
        self.assertEqual(code, 2)
        self.assertIn('java.lang.ArithmeticException', out)

    def test_if_while_nested(self):
        m = Jvm('f(n: int) returns c: int uses i: int, j: int\n'
                '{ c = 0; i = 0; while (i < n) { j = 0; while (j < i) { if (j - (j / 2) * 2 == 0) c = c + 1; j = j + 1; } i = i + 1; } }',
                'Nest')
        want = sum(1 for i in range(6) for j in range(i) if j % 2 == 0)
        self.assertEqual(m.val('f', 6), str(want))

    def test_recursion(self):
        m = Jvm('fib(n: int) returns r: int uses a: int, b: int\n'
                '{ if (n < 2) r = n; else { a = fib(n - 1); b = fib(n - 2); r = a + b; } }\n'
                'fact(n: int) returns r: int uses t: int { if (n <= 1) r = 1; else { t = fact(n - 1); r = n * t; } }', 'Rec')
        self.assertEqual(m.val('fib', 15), '610')
        self.assertEqual(m.val('fact', 10), '3628800')

    def test_uninitialised_variables_are_zero(self):
        m = Jvm('f(x: int) returns r: int uses t: int { if (x > 0) t = 1; r = t; }', 'Unin')
        self.assertEqual(m.val('f', 5), '1')
        self.assertEqual(m.val('f', -5), '0')

    def test_optimizer_does_not_change_results(self):
        a, b = Jvm(src('loops.funny'), 'OptA', passes=()), Jvm(src('loops.funny'), 'OptB', passes=('const', 'alg', 'cse', 'dce'))
        for fn, args in (('sumto', (9,)), ('fact', (6,)), ('gcd', (84, 36)), ('sumarr', ('[3,4,5]',))):
            self.assertEqual(a.val(fn, *args), b.val(fn, *args), fn)

    def test_example_programs_compile_and_run(self):
        m = Jvm(src('sample_hw2.funny'), 'Sample')
        self.assertEqual(m.val('gcd', 12, 18), '6')
        self.assertEqual(m.val('divide', 17, 5), '(3, 2)')
        self.assertEqual(m.val('caller', 17, 5), '(3, 0)')       # q > 0 и r != 0 -> else: r = 0


@needs_jvm
class MultipleReturns(unittest.TestCase):
    """Финал / 5 баллов: кортежные вызовы. Режим по умолчанию: int[] (все int) / Object[] (если есть массив)."""

    @classmethod
    def setUpClass(cls):
        cls.t = Jvm(src('tuples.funny'), 'TupA')

    def test_two_and_three_values_in_order_of_returns(self):
        self.assertEqual(self.t.val('divide', 17, 5), '(3, 2)')
        self.assertEqual(self.t.val('stats', 7, 3), '(10, 4, 21)')

    def test_tuple_call_unpacks(self):
        self.assertEqual(self.t.val('caller', 17, 5), '(4, 2)')
        self.assertEqual(self.t.val('useStats', 3, 2), '50106')

    def test_mixed_int_and_array_returns(self):
        self.assertEqual(self.t.val('mixed', 4, '[1,2]'), '(8, [4,2])')

    def test_return_type_is_int_array(self):
        acc, methods = read_class(os.path.join(self.t.dir, 'TupA.class'))
        desc = {n: d for n, _, d in methods}
        self.assertEqual(desc['divide'], '(II)[I')
        self.assertEqual(desc['stats'], '(II)[I')
        self.assertEqual(desc['mixed'], '(ILImmutableIntArray;)[Ljava/lang/Object;')

    def test_exception_inside_callee_propagates(self):
        code, out = self.t.run('caller', 1, 0)
        self.assertEqual(code, 2)
        self.assertIn('ArithmeticException', out)


@needs_jvm
class AbiAndCli(unittest.TestCase):
    """Финал / 5 баллов: CLI/скрипт: .funny -> .class и запуск; ABI: один public final класс, public static методы."""

    def test_one_public_final_class_with_public_static_methods(self):
        m = Jvm(src('loops.funny'), 'Abi')
        classes = sorted(f for f in os.listdir(m.dir) if f.endswith('.class'))
        self.assertIn('Abi.class', classes)
        self.assertEqual([c for c in classes if c.startswith('Abi')], ['Abi.class'])       # один класс на модуль
        acc, methods = read_class(os.path.join(m.dir, 'Abi.class'))
        self.assertTrue(acc & ACC_PUBLIC and acc & ACC_FINAL)
        pub = {n for n, a, _ in methods if a & ACC_PUBLIC and a & ACC_STATIC}
        self.assertEqual(pub, {'sumto', 'fact', 'gcd', 'sumarr', 'fill'})               # имена = имена функций Funny

    def test_cli_compile_creates_class(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, 'prog.funny')
        with open(p, 'w') as f:
            f.write('f(x: int) returns r: int { r = x + 1; }')
        self.assertEqual(funnyc.main(['compile', p, '-o', os.path.join(d, 'o')]), 0)
        for n in ('prog.j', 'prog.class', 'ImmutableIntArray.class', 'FunnyRunner.class'):
            self.assertTrue(os.path.exists(os.path.join(d, 'o', n)), n)

    def test_cli_run_prints_result_and_exit_codes(self):
        script = os.path.join(HERE, 'funnyc.py')
        ok = subprocess.run(['python3', script, 'run', os.path.join(HERE, 'examples', 'loops.funny'), 'gcd', '12', '18'],
                            capture_output=True, text=True)
        self.assertEqual((ok.returncode, ok.stdout.strip()), (0, '6'))
        d = tempfile.mkdtemp()
        p = os.path.join(d, 'x.funny')
        with open(p, 'w') as f:
            f.write('f(a: int, b: int) returns q: int { q = a / b; }')
        exc = subprocess.run(['python3', script, 'run', p, 'f', '1', '0'], capture_output=True, text=True)
        self.assertEqual(exc.returncode, 2)
        self.assertIn('EXCEPTION java.lang.ArithmeticException', exc.stdout)
        bad = subprocess.run(['python3', script, 'run', os.path.join(HERE, 'examples', 'demo_error.funny'), 'f', '1'],
                             capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        self.assertIn('demo_error.funny:4:3: ошибка:', bad.stderr)

    def test_cli_no_assemble_writes_only_j(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, 'prog.funny')
        with open(p, 'w') as f:
            f.write('f(x: int) returns r: int { r = x + 1; }')
        self.assertEqual(funnyc.main(['compile', p, '--no-assemble', '-o', os.path.join(d, 'j')]), 0)
        self.assertTrue(os.path.exists(os.path.join(d, 'j', 'prog.j')))
        self.assertFalse(os.path.exists(os.path.join(d, 'j', 'prog.class')))

    def test_every_example_compiles_in_every_mode(self):
        for f in ('loops', 'growarray', 'tuples', 'contracts', 'sample_hw2'):
            for kw in ({}, {'ret_mode': 'record'}, {'runtime_asserts': True}, {'passes': ()}):
                files, errs = funny_jvm.compile_module(src(f + '.funny'), 'X', **kw)
                self.assertEqual(errs, [], (f, kw))
                self.assertIn('X.j', files)


class NegativeCompile(unittest.TestCase):
    """Финал / 5 баллов: негативные сценарии — ошибки типов/семантики (без запуска JVM)."""

    def bad(self, text):
        files, errs = funny_jvm.compile_module(text, 'N')
        self.assertEqual(files, {})
        self.assertTrue(errs)
        return [str(e) for e in errs]

    def test_no_class_generated_on_errors(self):
        self.bad('f(x: int) returns r: int { x = 1; r = x; }')
        self.bad('f(a: int[]) returns r: int { a[0] = 1; r = 0; }')
        self.bad('f() returns r: int { r = g(); }')
        self.bad('g() returns a: int, b: int { a = 1; b = 2; }\nf() returns r: int uses x: int { x = g(); r = x; }')
        self.bad('f(a: int[]) returns r: int { r = a; }')
        self.bad('f() returns r: int { r = 1 }')

    def test_diagnostics_carry_positions(self):
        for m in self.bad('f(x: int) returns r: int {\n  x = 2;\n  r = y;\n}'):
            self.assertRegex(m, r'^\d+:\d+: ошибка: ')


# ---------------------------------------------------------------- БОНУС 1: --runtime-asserts
@needs_jvm
class BonusRuntimeAsserts(unittest.TestCase):
    """Бонус: с флагом нарушение assert/assume/requires/ensures/invariant -> исключение; без флага — не влияет."""

    PROG = src('contracts.funny')

    @classmethod
    def setUpClass(cls):
        cls.on = Jvm(cls.PROG, 'AOn', runtime_asserts=True)
        cls.off = Jvm(cls.PROG, 'AOff', runtime_asserts=False)

    def test_correct_runs_identical_with_and_without_flag(self):
        for fn, a in (('abs', -5), ('abs', 5), ('sumto', 10), ('sumto', 0)):
            self.assertEqual(self.on.val(fn, a), self.off.val(fn, a), (fn, a))

    def test_requires_violation(self):
        code, out = self.on.run('abs', -2147483648)
        self.assertEqual(code, 2)
        self.assertIn('java.lang.AssertionError: requires violated at 2:1', out)
        self.assertEqual(self.off.run('abs', -2147483648), (0, '-2147483648'))
        self.assertEqual(self.on.run('sumto', -1)[0], 2)
        self.assertEqual(self.off.run('sumto', -1), (0, '0'))

    def test_ensures_violation(self):
        code, out = self.on.run('wrong', 5)
        self.assertEqual(code, 2)
        self.assertIn('ensures violated', out)
        self.assertEqual(self.off.run('wrong', 5), (0, '5'))

    def test_assume_violation(self):
        code, out = self.on.run('wrong', -1)
        self.assertEqual(code, 2)
        self.assertIn('assume violated at 29:3', out)
        self.assertEqual(self.off.run('wrong', -1), (0, '-1'))

    def test_assert_and_invariant_statements(self):
        t = ('f(x: int) returns r: int { r = x; assert r > 0; }\n'
             'g(x: int) returns r: int uses i: int\n'
             '{ i = 0; r = 0; while (i < x) invariant r == 0 { r = r + 1; i = i + 1; } }')
        on, off = Jvm(t, 'SOn', runtime_asserts=True), Jvm(t, 'SOff')
        code, out = on.run('f', -1)
        self.assertEqual(code, 2)
        self.assertIn('assert violated at 1:35', out)
        self.assertEqual(off.run('f', -1), (0, '-1'))
        code, out = on.run('g', 2)
        self.assertEqual(code, 2)
        self.assertIn('invariant violated', out)
        self.assertEqual(off.run('g', 2), (0, '2'))     # цикл отработал штатно: инвариант не проверяется
        self.assertEqual(on.run('f', 1), (0, '1'))

    def test_flag_changes_bytecode_only_when_set(self):
        a, _ = funny_jvm.compile_module(self.PROG, 'Z', runtime_asserts=False)
        b, _ = funny_jvm.compile_module(self.PROG, 'Z', runtime_asserts=True)
        self.assertNotIn('AssertionError', a['Z.j'])
        self.assertIn('AssertionError', b['Z.j'])

    def test_cli_flag(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, 'c.funny')
        with open(p, 'w') as f:
            f.write(self.PROG)
        script = os.path.join(HERE, 'funnyc.py')
        run = lambda *x: subprocess.run(['python3', script, 'run', p, *x], capture_output=True, text=True)
        self.assertEqual(run('wrong', '5').returncode, 0)
        r = run('wrong', '5', '--runtime-asserts')
        self.assertEqual(r.returncode, 2)
        self.assertIn('AssertionError', r.stdout)


# ---------------------------------------------------------------- БОНУС 2: --ret record
@needs_jvm
class BonusRecordReturns(unittest.TestCase):
    """Бонус: record/POJO для функций с несколькими возвратами (2 и 3 значения), вызывающая сторона распаковывает поля."""

    @classmethod
    def setUpClass(cls):
        cls.t = Jvm(src('tuples.funny'), 'TupR', ret_mode='record')

    def test_result_classes_generated(self):
        for fn in ('divide', 'stats', 'mixed', 'caller'):          # у каждой функции с >1 возвратом свой POJO
            self.assertTrue(os.path.exists(os.path.join(self.t.dir, f'TupR${fn}$Result.class')), fn)
        self.assertFalse(os.path.exists(os.path.join(self.t.dir, 'TupR$useStats$Result.class')))   # один возврат — без POJO

    def test_result_class_shape(self):
        acc, methods = read_class(os.path.join(self.t.dir, 'TupR$stats$Result.class'))
        self.assertTrue(acc & ACC_PUBLIC and acc & ACC_FINAL)
        self.assertIn(('<init>', ACC_PUBLIC, '(III)V'), methods)
        with open(os.path.join(self.t.dir, 'TupR$stats$Result.j'), encoding='utf-8') as f:
            j = f.read()
        for fld in ('s', 'd', 'p'):
            self.assertIn(f'.field public final {fld} I', j)

    def test_method_returns_pojo(self):
        _, methods = read_class(os.path.join(self.t.dir, 'TupR.class'))
        desc = {n: d for n, _, d in methods}
        self.assertEqual(desc['divide'], '(II)LTupR$divide$Result;')
        self.assertEqual(desc['stats'], '(II)LTupR$stats$Result;')

    def test_results_same_as_array_mode(self):
        arr = Jvm(src('tuples.funny'), 'TupA2')
        for fn, args in (('divide', (17, 5)), ('stats', (7, 3)), ('caller', (17, 5)), ('useStats', (3, 2)),
                         ('mixed', (4, '[1,2]'))):
            self.assertEqual(self.t.val(fn, *args), arr.val(fn, *args), fn)

    def test_caller_unpacks_fields(self):
        self.assertEqual(self.t.val('caller', 17, 5), '(4, 2)')
        self.assertEqual(self.t.val('useStats', 3, 2), '50106')

    def test_record_with_array_field(self):
        self.assertEqual(self.t.val('mixed', 4, '[1,2]'), '(8, [4,2])')

    def test_default_mode_makes_no_pojo(self):
        files, _ = funny_jvm.compile_module(src('tuples.funny'), 'Q')
        self.assertEqual(list(files), ['Q.j'])


if __name__ == '__main__':
    unittest.main()

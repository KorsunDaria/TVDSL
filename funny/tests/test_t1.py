#!/usr/bin/env python3
"""T1: семантика, IR (TAC) + CFG + оптимизации, маппинг типов на JVM, прототип кодогенерации, тесты ошибок и запуска."""
import os
import unittest

from helpers import HAVE_JAVA, HERE, Jvm, read_class, src
import funny_checker as C
import funny_ir as I
import funny_jvm

ACC_PUBLIC, ACC_STATIC, ACC_FINAL = 0x1, 0x8, 0x10


def errs(text):
    return [str(e) for e in C.check(text)[1]]


def ir(text, passes=('const', 'alg', 'dce'), name='f'):
    res, e = I.compile_text(text, set(passes))
    assert not e, e
    r = [x for x in res if x['name'] == name][0]
    return [str(i).strip() for i in r['ir1'].code], r


class Semantics(unittest.TestCase):
    """T1 / 4 балла: проверки имён и типов, запрет записи в параметры и параметры-массивы, позиции ошибок."""

    def assertErr(self, text, fragment, pos=None):
        e = errs(text)
        hit = [m for m in e if fragment in m]
        self.assertTrue(hit, e)
        if pos:
            self.assertTrue(hit[0].startswith(pos + ':'), hit[0])

    def test_write_to_param_forbidden(self):
        self.assertErr('f(x: int) returns r: int { x = 1; r = x; }', 'только для чтения', '1:28')

    def test_write_to_array_param_forbidden(self):
        self.assertErr('f(a: int[]) returns r: int { a[0] = 1; r = 0; }', 'только для чтения', '1:30')

    def test_write_to_param_via_tuple_forbidden(self):
        self.assertErr('g() returns a: int, b: int { a = 1; b = 2; }\n'
                       'f(x: int) returns r: int uses y: int { x, y = g(); r = y; }', 'только для чтения', '2:40')

    def test_copy_then_update_allowed(self):
        self.assertEqual(errs('f(a: int[]) returns b: int[] { b = a; b[0] = 1; }'), [])

    def test_undeclared_variable(self):
        self.assertErr('f() returns r: int { r = y; }', "'y' не объявлена", '1:26')

    def test_unknown_function(self):
        self.assertErr('f() returns r: int { r = nope(1); }', "неизвестная функция 'nope'", '1:26')

    def test_function_must_be_defined_before_use(self):
        self.assertErr('f() returns r: int { r = g(); }\ng() returns r: int { r = 1; }', "неизвестная функция 'g'")

    def test_arity_and_argument_types(self):
        g = 'g(x: int, a: int[]) returns r: int { r = x; }\n'
        self.assertErr(g + 'f() returns r: int { r = g(1); }', "ожидает 2 арг., передано 1", '2:26')
        self.assertErr(g + 'f(a: int[]) returns r: int { r = g(a, a); }', 'аргумент 1', '2:36')

    def test_tuple_mismatch(self):
        g = 'g() returns a: int, b: int { a = 1; b = 2; }\n'
        self.assertErr(g + 'f() returns r: int uses x: int { x = g(); r = x; }', 'возвращает 2')
        self.assertErr(g + 'f() returns r: int uses x: int, y: int, z: int { x, y, z = g(); r = x; }',
                       'слева 3 переменных')

    def test_type_mismatch_in_assignment_and_ops(self):
        self.assertErr('f(a: int[]) returns r: int { r = a; }', "нельзя присвоить int[] переменной 'r'")
        self.assertErr('f(a: int[]) returns r: int { r = a + 1; }', "операнд '+': ожидается int, получено int[]")
        self.assertErr('f(x: int) returns r: int { r = x[0]; }', "'x' не массив")
        self.assertErr('f(x: int) returns r: int { r = length(x); }', 'аргумент 1')

    def test_array_index_and_value_must_be_int(self):
        self.assertErr('f(a: int[]) returns b: int[] { b = a; b[a] = 1; }', 'индекс: ожидается int')

    def test_condition_must_be_comparison(self):
        self.assertTrue(P_errors('f(x: int) returns r: int { if (x) r = 1; }'))

    def test_duplicates(self):
        self.assertErr('f(x: int, x: int) returns r: int { r = 1; }', "повторное объявление переменной 'x'")
        self.assertErr('f() returns r: int { r = 1; }\nf() returns r: int { r = 2; }', "повторное определение 'f'", '2:1')

    def test_many_errors_sorted_by_position(self):
        out = errs(src('demo_error.funny'))
        self.assertEqual([m.split(':')[0] + ':' + m.split(':')[1] for m in out], ['4:3', '5:3', '6:3', '7:7'])

    def test_valid_examples_have_no_errors(self):
        for f in ('loops.funny', 'growarray.funny', 'tuples.funny', 'contracts.funny', 'sample_hw2.funny'):
            self.assertEqual(errs(src(f)), [], f)


def P_errors(text):
    import funny_parser as P
    return P.parse(text).errors


class IrAndCfg(unittest.TestCase):
    """T1 / 4 балла: TAC, CFG, распространение констант/упрощения, локальный DCE, (опционально) CSE."""

    def test_tac_shape(self):
        code, _ = ir('f(a: int, b: int) returns r: int { r = a * b + 1; }', passes=())
        self.assertEqual(code, ['entry:', '%t1 = mul a b', 'r = add %t1 1', 'ret r'])

    def test_cfg_of_while(self):
        _, r = ir('f(n: int) returns s: int uses i: int { i = 0; s = 0; while (i < n) { i = i + 1; s = s + i; } }', passes=())
        cfg = {b.label: b.succs for b in r['bb0']}
        self.assertEqual(cfg['entry'], ['L1'])                 # entry -> заголовок цикла
        self.assertEqual(sorted(cfg['L1']), ['L2', 'L3'])      # заголовок -> тело / выход
        self.assertEqual(cfg['L2'], ['L1'])                    # обратное ребро
        self.assertEqual(cfg['L3'], [])

    def test_cfg_of_if_else(self):
        _, r = ir('f(x: int) returns r: int { if (x > 0) r = 1; else r = 2; }', passes=())
        cfg = {b.label: b.succs for b in r['bb0']}
        self.assertEqual(len(cfg['entry']), 2)
        self.assertTrue(all(len(v) <= 1 for k, v in cfg.items() if k != 'entry'))

    def test_constant_propagation_and_folding(self):
        code, _ = ir('f(x: int) returns r: int uses t: int, u: int { t = 2 + 3 * 4; u = x * 1 + 0; r = t + u; }')
        self.assertEqual(code, ['entry:', 'r = add 14 x', 'ret r'])

    def test_folding_wraps_to_32_bit(self):
        code, _ = ir('f() returns r: int { r = 2147483647 + 1; }')
        self.assertEqual(code, ['entry:', 'r = mov -2147483648', 'ret r'])

    def test_constant_branch_folded(self):
        code, _ = ir('f(x: int) returns r: int { if (1 < 2) r = x; else r = 0; }')
        self.assertEqual(code, ['entry:', 'r = mov x', 'ret r'])

    def test_algebraic_simplifications(self):
        for expr, want in (('x + 0', 'r = mov x'), ('x * 1', 'r = mov x'), ('x * 0', 'r = mov 0'),
                           ('x - x', 'r = mov 0'), ('x / 1', 'r = mov x')):
            code, _ = ir(f'f(x: int) returns r: int {{ r = {expr}; }}')
            self.assertEqual(code[1], want, expr)

    def test_local_dce_removes_dead_pure_code(self):
        code, _ = ir('f(x: int) returns r: int uses d: int { d = x * 3; d = 5; r = x; }')
        self.assertEqual(code, ['entry:', 'r = mov x', 'ret r'])

    def test_dce_keeps_instructions_that_can_throw(self):
        code, _ = ir('f(a: int, b: int) returns r: int uses d: int { d = a / b; r = 1; }')
        self.assertIn('d = div a b', code)                                   # деление на 0 должно остаться видимым
        code, _ = ir('f(a: int[], i: int) returns r: int uses d: int { d = a[i]; r = 1; }')
        self.assertIn('d = aload a i', code)                                 # выход за границы тоже
        code, _ = ir('f(a: int[]) returns b: int[] uses c: int[] { c = a; c[0] = 1; b = a; }')
        self.assertTrue(any(l.startswith('c = aupd') for l in code), code)   # запись по индексу может бросить

    def test_division_by_zero_constant_not_folded(self):
        code, _ = ir('f() returns r: int { r = 1 / 0; }')
        self.assertTrue(any('div' in l for l in code), code)

    def test_cse(self):
        code, _ = ir('f(a: int, b: int) returns r: int uses x: int, y: int { x = a * b; y = a * b; r = x + y; }',
                     passes=('cse',))
        self.assertEqual(code[2], 'y = mov x')

    def test_optimizations_preserve_semantics(self):
        txt = src('loops.funny')
        p0 = I.program(I.compile_text(txt, set())[0], 'ir1')
        p1 = I.program(I.compile_text(txt, I.PASSES)[0], 'ir1')
        for n in range(-2, 12):
            for fn in ('sumto', 'fact'):
                self.assertEqual(I.run(p0, fn, [n]), I.run(p1, fn, [n]))
        for x in range(0, 15):
            for y in range(0, 15):
                self.assertEqual(I.run(p0, 'gcd', [x, y]), I.run(p1, 'gcd', [x, y]))
        for a in ([], [1, 2, 3]):
            self.assertEqual(I.run(p0, 'fill', [a, 7]), I.run(p1, 'fill', [a, 7]))

    def test_optimizer_reduces_code(self):
        res, _ = I.compile_text(src('loops.funny'), {'const', 'alg', 'dce'})
        self.assertTrue(all(r['m1']['instrs'] <= r['m0']['instrs'] for r in res))
        self.assertTrue(any(r['m1']['instrs'] < r['m0']['instrs'] for r in res))

    def test_ir_interpreter_array_semantics(self):
        p = I.program(I.compile_text(src('growarray.funny'), set())[0], 'ir1')
        self.assertEqual(I.run(p, 'growarray', []), ([42], [42, 0, 0, 17]))
        with self.assertRaises(I.Trap):
            I.run(I.program(I.compile_text('f(a: int[]) returns b: int[] { b = a; b[0-1] = 1; }', set())[0], 'ir1'),
                  'f', [[1]])

    def test_ir_text_and_json_reports(self):
        res, _ = I.compile_text(src('loops.funny'), {'const', 'alg', 'dce'})
        self.assertIn('-- IR до --', I.text_report(res, {'dce'}))
        self.assertIn('"cfg"', I.json_report(res, {'dce'}))
        self.assertIn('digraph', I.cfg_dot('f', res[0]['bb1']))


class TypeMappingAndAbi(unittest.TestCase):
    """T1 / 3 балла: типы int/ImmutableIntArray, схема многозначного возврата через int[]."""

    def jfiles(self, text, **kw):
        files, e = funny_jvm.compile_module(text, 'J', **kw)
        self.assertEqual(e, [])
        return files

    def test_descriptors(self):
        j = self.jfiles('f(x: int, a: int[]) returns r: int { r = x; }\n'
                        'g(a: int[]) returns b: int[] { b = a; }')['J.j']
        self.assertIn('.method public static f(ILImmutableIntArray;)I', j)
        self.assertIn('.method public static g(LImmutableIntArray;)LImmutableIntArray;', j)

    def test_multi_return_is_int_array_when_all_int(self):
        j = self.jfiles('f(a: int) returns x: int, y: int, z: int { x = a; y = a; z = a; }')['J.j']
        self.assertIn('.method public static f(I)[I', j)
        self.assertIn('newarray int', j)

    def test_multi_return_with_array_uses_object_array(self):
        j = self.jfiles('f(a: int) returns x: int, b: int[] { x = a; b[0] = a; }')['J.j']
        self.assertIn(')[Ljava/lang/Object;', j)

    def test_arrays_initialised_with_empty_array(self):
        j = self.jfiles('f() returns b: int[] uses c: int[] { c[0] = 1; b = c; }')['J.j']
        self.assertIn('invokestatic ImmutableIntArray/of([I)LImmutableIntArray;', j)
        self.assertIn('newarray int', j)

    def test_array_update_is_invokevirtual_with(self):
        j = self.jfiles('f(a: int[]) returns b: int[] { b = a; b[1] = 2; }')['J.j']
        self.assertIn('invokevirtual ImmutableIntArray/with(II)LImmutableIntArray;', j)

    def test_class_header(self):
        j = self.jfiles('f(x: int) returns r: int { r = x; }')['J.j']
        self.assertEqual(j.splitlines()[0], '.class public final J')


@unittest.skipUnless(HAVE_JAVA, 'нужны java и Jasmin')
class CodegenPrototype(unittest.TestCase):
    """T1 / 2 балла: AST -> IR -> байт-код: выражения, присваивания, if/while; / 5 баллов: запуск на JVM и сверка."""

    @classmethod
    def setUpClass(cls):
        cls.loops = Jvm(src('loops.funny'), 'Loops')
        cls.expr = Jvm('f(a: int, b: int) returns r: int { r = (a + b) * (a - b) / 2 - -a; }\n'
                       'cmp(a: int, b: int) returns r: int\n'
                       '{ if (a < b and not (a == 0) or b == 7) r = 1; else r = 0; }\n'
                       'loop(n: int) returns s: int uses i: int { i = 0; s = 0; while (i < n) { s = s + i * i; i = i + 1; } }',
                       'Expr')

    def test_expressions(self):
        for a, b in ((7, 3), (-5, 4), (0, 9), (100, -7)):
            self.assertEqual(self.expr.val('f', a, b), str(int((a + b) * (a - b) / 2) + a))

    def test_if_with_boolean_connectives(self):
        for a, b, want in ((1, 2, 1), (0, 2, 0), (5, 7, 1), (5, 5, 0), (0, 7, 1)):
            self.assertEqual(self.expr.val('cmp', a, b), str(want), (a, b))

    def test_while(self):
        self.assertEqual(self.expr.val('loop', 5), '30')
        self.assertEqual(self.expr.val('loop', 0), '0')

    def test_jvm_matches_ir_interpreter(self):
        prog = I.program(I.compile_text(src('loops.funny'), {'const', 'alg', 'dce'})[0], 'ir1')
        for x, y in ((0, 0), (7, 0), (21, 14), (35, 10), (9, 9)):
            self.assertEqual(self.loops.val('gcd', x, y), str(I.run(prog, 'gcd', [x, y])[0]))
        for n in range(0, 12):
            self.assertEqual(self.loops.val('fact', n), str(I.run(prog, 'fact', [n])[0]))

    def test_loops_example(self):
        self.assertEqual(self.loops.val('sumto', 10), '55')
        self.assertEqual(self.loops.val('fact', 5), '120')
        self.assertEqual(self.loops.val('gcd', 12, 18), '6')
        self.assertEqual(self.loops.val('sumarr', '[1,2,3,4]'), '10')
        self.assertEqual(self.loops.val('fill', '[1,2,3]', 7), '[7,7,7]')

    def test_integer_arithmetic_is_32_bit(self):
        self.assertEqual(self.loops.val('fact', 13), '1932053504')

    def test_runtime_errors_against_jvm(self):
        m = Jvm('f(a: int, b: int) returns q: int { q = a / b; }\n'
                'g(a: int[], i: int) returns r: int { r = a[i]; }', 'Exc')
        code, out = m.run('f', 1, 0)
        self.assertEqual((code, 'ArithmeticException' in out), (2, True))
        code, out = m.run('g', '[1,2]', 2)
        self.assertEqual((code, 'ArrayIndexOutOfBoundsException' in out), (2, True))
        self.assertEqual(m.val('g', '[1,2]', 1), '2')

    def test_class_file_is_valid_class(self):
        acc, methods = read_class(os.path.join(self.loops.dir, 'Loops.class'))
        self.assertTrue(acc & ACC_PUBLIC and acc & ACC_FINAL)
        names = {n for n, _, _ in methods}
        self.assertTrue({'sumto', 'fact', 'gcd', 'sumarr', 'fill'} <= names)


if __name__ == '__main__':
    unittest.main()

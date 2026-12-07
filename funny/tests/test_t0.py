#!/usr/bin/env python3
"""T0: лексер/парсер/обессахаривание, AST + вывод типов, эталонные тесты и синтаксические ошибки.
Запуск: python3 -m unittest tests.test_t0 -v   (из корня проекта)  или  python3 -m unittest discover -s tests"""

import unittest

import helpers                                 
from helpers import src
import funny_checker as C
import funny_ir as I
import lexer as L
import funny_parser as P

TRANS, ACCEPT, START, _, STATS = L.build_pipeline()


def toks(text):
    return [(t.type, t.lexeme) for t in L.tokenize(text, TRANS, ACCEPT, START)]


def ast(text):
    r = P.parse(text)
    assert not r.errors, [str(e) for e in r.errors]
    return P.to_dict(r.ast)


def syntax_errors(text):
    return [str(d) for d in P.parse(text).errors]


class LexerGolden(unittest.TestCase):
    """T0 / 6 баллов: лексер — эталонные токены."""

    def test_golden_tokens(self):
        self.assertEqual(toks('f(x: int) returns r: int { r = x + 1; } // коммент'), [
            ('IDENT', 'f'), ('LPAREN', '('), ('IDENT', 'x'), ('COLON', ':'), ('KW_INT', 'int'),
            ('RPAREN', ')'), ('KW_RETURNS', 'returns'), ('IDENT', 'r'), ('COLON', ':'),
            ('KW_INT', 'int'), ('LBRACE', '{'), ('IDENT', 'r'), ('ASSIGN', '='), ('IDENT', 'x'),
            ('PLUS', '+'), ('INT', '1'), ('SEMI', ';'), ('RBRACE', '}')])

    def test_operators_longest_match(self):
        self.assertEqual([t for t, _ in toks('== != <= >= < > = -> => |')],
                         ['EQ', 'NEQ', 'LE', 'GE', 'LT', 'GT', 'ASSIGN', 'ARROW', 'FAT_ARROW', 'PIPE'])

    def test_keywords_vs_identifiers(self):
        self.assertEqual(toks('length lengthy int1 while whilex'),
                         [('KW_LENGTH', 'length'), ('IDENT', 'lengthy'), ('IDENT', 'int1'),
                          ('KW_WHILE', 'while'), ('IDENT', 'whilex')])

    def test_all_annotation_keywords(self):
        for kw in ('requires', 'ensures', 'invariant', 'assert', 'assume', 'uses', 'forall', 'exists',
                   'true', 'false', 'not', 'and', 'or', 'if', 'else', 'function'):
            self.assertEqual(toks(kw), [('KW_' + kw.upper(), kw)], kw)

    def test_int_literals(self):
        self.assertEqual(toks('0 7 120'), [('INT', '0'), ('INT', '7'), ('INT', '120')])
        self.assertEqual(toks('01'), [('INT', '0'), ('INT', '1')])          # ведущие нули не допускаются

    def test_whitespace_and_comments_skipped(self):
        self.assertEqual(toks('a // всё до конца строки: кириллица ok\n  b'), [('IDENT', 'a'), ('IDENT', 'b')])

    def test_error_token(self):
        self.assertEqual(toks('a $ b'), [('IDENT', 'a'), ('ERROR', '$'), ('IDENT', 'b')])
        self.assertEqual(toks('a_b'), [('IDENT', 'a'), ('ERROR', '_'), ('IDENT', 'b')])   # '_' не входит в IDENT

    def test_automata_pipeline(self):
        self.assertGreater(STATS['nfa_states'], STATS['dfa_states'] - 1)
        self.assertLessEqual(STATS['min_dfa_states'], STATS['dfa_states'])


class ParserGolden(unittest.TestCase):
    """T0 / 6 баллов: парсер — эталонное AST."""

    def test_golden_ast_function(self):
        self.assertEqual(ast('f(x: int) returns r: int { r = x + 1; }'), {
            'node': 'Module', 'decls': [{
                'node': 'Function', 'name': 'f',
                'params': [{'node': 'VarDef', 'name': 'x', 'type': 'int'}],
                'requires': None,
                'returns': [{'node': 'VarDef', 'name': 'r', 'type': 'int'}],
                'ensures': None, 'locals': [],
                'body': {'node': 'Block', 'stmts': [{
                    'node': 'Assign', 'target': 'r',
                    'value': {'node': 'BinOp', 'op': '+', 'left': {'node': 'Var', 'name': 'x'},
                              'right': {'node': 'Num', 'value': 1}}}]}}]})

    def test_precedence_and_associativity(self):
        def rhs(e):
            return ast(f'f() returns r: int {{ r = {e}; }}')['decls'][0]['body']['stmts'][0]['value']

        def show(n):
            if n['node'] == 'Num':
                return str(n['value'])
            if n['node'] == 'Var':
                return n['name']
            if n['node'] == 'Neg':
                return f"(-{show(n['operand'])})"
            return f"({show(n['left'])} {n['op']} {show(n['right'])})"
        self.assertEqual(show(rhs('1 + 2 * 3')), '(1 + (2 * 3))')
        self.assertEqual(show(rhs('1 - 2 - 3')), '((1 - 2) - 3)')           # левая ассоциативность
        self.assertEqual(show(rhs('8 / 4 / 2')), '((8 / 4) / 2)')
        self.assertEqual(show(rhs('(1 + 2) * 3')), '((1 + 2) * 3)')
        self.assertEqual(show(rhs('-x * 2')), '((-x) * 2)')

    def test_statements_shape(self):
        t = ('f(a: int, b: int) returns q: int, r: int uses i: int\n'
             '{ if (a < b) q = 1; else q = 2; while (i != 0) i = i - 1; q, r = f(a, b); assert q == 1; assume r >= 0; }')
        stmts = ast(t)['decls'][0]['body']['stmts']
        self.assertEqual([s['node'] for s in stmts], ['If', 'While', 'TupleAssign', 'Assert', 'Assume'])
        self.assertEqual(stmts[2]['targets'], ['q', 'r'])
        self.assertEqual(stmts[2]['call']['name'], 'f')

    def test_dangling_else_binds_to_nearest_if(self):
        s = ast('f(a: int) returns r: int { if (a > 0) if (a > 1) r = 1; else r = 2; }')
        outer = s['decls'][0]['body']['stmts'][0]
        self.assertIsNone(outer['orelse'])
        self.assertIsNotNone(outer['then']['orelse'])

    def test_contracts_and_formulas(self):
        t = ('pos(x: int) => x > 0\n'
             'f(x: int) requires pos(x) returns y: int ensures y > x uses i: int\n'
             '{ i = 0; while (i < 3) invariant i >= 0 and i <= 3 i = i + 1; y = x + 1; }')
        d = ast(t)['decls']
        self.assertEqual(d[0]['node'], 'Formula')
        self.assertEqual(d[1]['requires']['node'], 'FormulaRef')
        self.assertEqual(d[1]['ensures']['node'], 'Compare')
        self.assertEqual(d[1]['body']['stmts'][1]['invariant']['node'], 'And')

    def test_node_positions(self):
        res = P.parse('f() returns r: int {\n  r = 1;\n}')
        fn = res.ast.decls[0]
        self.assertEqual(fn.pos, (1, 1))
        self.assertEqual(fn.body.stmts[0].pos, (2, 3))

    def test_json_dump_roundtrips(self):
        import json
        json.dumps(ast(src('sample_hw2.funny')))


class Desugaring(unittest.TestCase):
    """T0 / 6 баллов: обессахаривание a[i] = v  ->  a = <функциональное обновление a с i, v>."""

    def test_ast_desugars_array_store(self):
        s = ast('f(a: int[]) returns b: int[] { b = a; b[1 + 1] = 7; }')['decls'][0]['body']['stmts'][1]
        self.assertEqual(s['node'], 'Assign')
        self.assertEqual(s['target'], 'b')
        self.assertEqual(s['value']['node'], 'ArrayUpdate')
        self.assertEqual(s['value']['array'], 'b')
        self.assertEqual(s['value']['index']['node'], 'BinOp')
        self.assertEqual(s['value']['value'], {'node': 'Num', 'value': 7})

    def test_ir_has_functional_update(self):
        res, errs = I.compile_text('f(a: int[], i: int) returns b: int[] { b = a; b[i] = 5; }', set())
        self.assertEqual(errs, [])
        ops = [i.op for i in res[0]['ir0'].code]
        self.assertIn('aupd', ops)
        upd = [i for i in res[0]['ir0'].code if i.op == 'aupd'][0]
        self.assertEqual((upd.dst, upd.args), ('b', ['b', 'i', 5]))

    def test_array_read_is_not_desugared(self):
        s = ast('f(a: int[]) returns r: int { r = a[0]; }')['decls'][0]['body']['stmts'][0]
        self.assertEqual(s['value']['node'], 'Index')


class SyntaxNegative(unittest.TestCase):
    """T0 / 6 баллов: отрицательные синтаксические сценарии (с позицией строка:столбец)."""

    CASES = {
        'нет закрывающей скобки параметров': 'f( returns r: int { }',
        'нет ; после присваивания': 'f() returns r: int { r = 1 }',
        'не закрыта {': 'f() returns r: int { r = 1;',
        'нет returns': 'f(x: int) { }',
        'тип без имени': 'f(: int) returns r: int { }',
        'параметр без типа': 'f(x) returns r: int { }',
        'неизвестный тип': 'f(x: float) returns r: int { }',
        'пустое выражение': 'f() returns r: int { r = ; }',
        'else без if': 'f() returns r: int { else r = 1; }',
        'if без скобок': 'f(x: int) returns r: int { if x > 0 r = 1; }',
        'условие — голое выражение': 'f(x: int) returns r: int { if (x + 1) r = 1; }',
        'неизвестный символ': 'f() returns r: int { r = 1 $ 2; }',
        'пустой модуль': '',
        'присваивание без цели': 'f() returns r: int { = 1; }',
        'индекс не закрыт': 'f(a: int[]) returns r: int { r = a[0; }',
        'кортеж не из вызова': 'f() returns a: int, b: int { a, b = 1; }',
    }

    def test_each_is_rejected_with_position(self):
        for name, text in self.CASES.items():
            errs = syntax_errors(text)
            self.assertTrue(errs, name)
            self.assertRegex(errs[0], r'^\d+:\d+: ошибка: ', name)

    def test_position_is_exact(self):
        self.assertEqual(syntax_errors('f() returns r: int {\n  r = 1\n}')[0],
                         '3:1: ошибка: ожидается \';\', получено \'}\'')

    def test_recovery_reports_several_errors(self):
        errs = syntax_errors('f() returns r: int {\n  r = ;\n  r = 1 2;\n  r = 3;\n}')
        self.assertGreaterEqual(len(errs), 2)

    def test_cli_exit_code_on_syntax_error(self):
        import os
        import tempfile
        import funnyc
        d = tempfile.mkdtemp()
        p = os.path.join(d, 'bad.funny')
        with open(p, 'w') as f:
            f.write('f() returns r: int { r = 1 }')
        self.assertEqual(funnyc.main(['compile', p, '-o', d]), 1)


class TypeInference(unittest.TestCase):
    """T0 / 6 баллов: AST с типами; тип локальной по первому присваиванию, параметры/возвраты — явные."""

    def check(self, text):
        a, errs = C.check(text)
        return a, [str(e) for e in errs]

    def test_local_type_from_first_assignment(self):
        a, errs = self.check('f(a: int[]) returns r: int { b = a; t = 1; r = t + b[0]; }')
        self.assertEqual(errs, [])
        self.assertEqual([(v.name, v.type) for v in a.decls[0].locals], [('b', 'int[]'), ('t', 'int')])

    def test_explicit_uses_declaration(self):
        a, errs = self.check('f() returns r: int uses i: int { i = 2; r = i; }')
        self.assertEqual(errs, [])
        self.assertEqual([(v.name, v.type) for v in a.decls[0].locals], [('i', 'int')])

    def test_type_is_fixed_by_first_assignment(self):
        _, errs = self.check('f(a: int[]) returns r: int { t = 1; t = a; r = t; }')
        self.assertTrue(any("нельзя присвоить int[] переменной 't' типа int" in e for e in errs), errs)

    def test_use_before_first_assignment(self):
        _, errs = self.check('f() returns r: int { r = t; t = 1; }')
        self.assertTrue(any("'t' не объявлена" in e for e in errs), errs)

    def test_typed_ast_dump_has_expression_types(self):
        a, _ = self.check('f(a: int[]) returns r: int { r = a[0] + length(a); }')
        d = C.dump(a)
        val = d['decls'][0]['body']['stmts'][0]['value']
        self.assertEqual(val['etype'], 'int')
        self.assertEqual(val['left']['etype'], 'int')

    def test_call_result_type_inferred(self):
        a, errs = self.check('g(x: int) returns b: int[] { b[x] = 1; }\n'
                             'f() returns r: int { t = g(2); r = t[2]; }')
        self.assertEqual(errs, [])
        self.assertEqual([(v.name, v.type) for v in a.decls[1].locals], [('t', 'int[]')])


if __name__ == '__main__':
    unittest.main()

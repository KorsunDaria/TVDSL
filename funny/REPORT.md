# T0 (20 баллов)

Проверка: python3 -m unittest discover -s tests -p "test_t0.py" -v

**6 баллов — Лексер/парсер, включая обессахаривание массивов**

1. Лексер.
   - lexer.py
   - Тесты: test_t0.py::LexerGolden
2. Парсер.
   - funny_parser.py
   - Тесты: test_t0.py::ParserGolden
3. Обессахаривание массивов.
   - funny_parser.py:454–467 — a[i] = v; в Assign(a, ArrayUpdate(a, i, v))
   - Тесты: test_t0.py::Desugaring

**6 баллов — AST + вывод типов локальных**

1. Явные типы параметров и возвращаемых: funny_parser.py:367 parse_var_def
2. Тип локальной по первому присваиванию: funny_checker.py:102 Checker.bind
3. Явное объявление локальных через uses поддерживается (parse_decl, 353; Checker.module, 68).
4. Тесты: test_t0.py::TypeInference

**6 баллов — Тесты: эталонные токены/AST/обессахаривание, отрицательные синтаксические сценарии**

1. Эталонные токены: LexerGolden.test_golden_tokens
2. Эталонное AST: ParserGolden.test_golden_ast_function, test_precedence_and_associativity, test_statements_shape.
3. Обессахаривание: класс Desugaring (3 теста).
4. Отрицательные синтаксические сценарии: SyntaxNegative

**2 балла — Отчёт и оформление**

- есть

# T1 (20 баллов)

Проверка: python3 -m unittest discover -s tests -p "test_t1.py" -v

**4 балла — Семантика: проверки имён/типов, запрет записи в параметры и параметры-массивы, ошибки с позициями**

1. Реализация: funny_checker.py, класс Checker.
2. Позиции: каждый узел AST хранит (строка, столбец) (Parser.mk);
3. Тесты: test_t1.py::Semantics

**4 балла — IR (TAC) + CFG + базовые оптимизации: распространение констант/упрощения, локальный DCE; опционально локальный CSE**

1. funny_ir.py
2. CFG: build_cfg (241) — базовые блоки; BB.succs (234) — преемники; reachable (257) — удаление недостижимых блоков; flatten (267) — обратно в линейный код.
   Вывод: python3 funnyc.py ir prog.funny [--dot] — .ir.txt, .ir.json, .cfg.dot, .conflicts.dot.
3. Оптимизации
   - Распространение констант и свёртка
   - Алгебраические упрощения
   - Локальный CSE
   - DCE по живости
4. Тесты: test_t1.py::IrAndCfg

**3 балла — Маппинг типов на JVM (int / ImmutableIntArray), схема многозначного возврата через int[]**

1. Типы: funny_jvm.py
2. Многозначный возврат: ret_desc
3. Тесты: test_t1.py::TypeMappingAndAbi

**2 балла — Прототип кодогенерации: выражения, присваивания, if/while → валидный байт-код**

1. IR → Jasmin: funny_jvm.py
2. Тесты: test_t1.py::CodegenPrototype

**5 баллов — Тесты: типовые ошибки; позитивные примеры → байт-код → запуск JVM, сверка вывода/исключений**

1. Типовые ошибки: Semantics и SyntaxNegative (выше)
2. Позитивные примеры → байт-код → запуск: CodegenPrototype, сверка JVM с интерпретатором IR (test_jvm_matches_ir_interpreter).
3. Исключения: test_runtime_errors_against_jvm

**2 балла — Отчёт и оформление**

- есть

# Финал (20 баллов)

Проверка: python3 -m unittest discover -s tests -v

**5 баллов — Полная генерация кода для подмножества Funny (кортежные вызовы, массивы, обессахаривание обновлений)**

1. Поддерживаемое подмножество: int и int[], арифметика + - * / и унарный минус, сравнения, and/or/not/-> в условиях, if/else, while, вызовы, length, чтение a[i], запись a[i] = v, кортежное присваивание a, b = f(...), assert/assume, requires/ensures/invariant.
2. Кортежные вызовы: funny_jvm.py — Jvm.ret, Jvm.call, ret_desc.
3. Массивы: aload → ImmutableIntArray.get, alen → length, aupd → with
4. Обессахаривание обновлений: парсер funny_parser.py:454–467 → IR aupd → invokevirtual with.
5. Тесты: test_final.py::Arrays, Programs, MultipleReturns;

**5 баллов — Исполнитель/рантайм: CLI/скрипт, принимающий .funny, выдающий .class и запускающий для проверки результатов/исключений**

1. CLI: funnyc.py (подкоманды compile, run, ir);
2. Рантайм: runtime/ImmutableIntArray.java
3. Коды возврата: 0 — успех, 1 — ошибка компиляции (файл:строка:столбец), 2 — исключение JVM, 3 — сбой ассемблера/рантайма.
4. Тесты: test_final.py::AbiAndCli

**5 баллов — Тесты: корректные программы (результат = эталон), отрицательные сценарии (типы/семантика), проверки времени выполнения JVM (деление на 0, выход за границы)**

1. Арифметика — Programs.test_arithmetic_and_wraparound, test_division_truncates_toward_zero.
2. if/while — Programs.test_if_while_nested; T1::CodegenPrototype.
3. Копирование массивов — Arrays.test_update_returns_new_array_and_never_mutates_argument, test_copy_semantics_alias_is_independent.
4. Запись в пустой массив и его расширение с проверкой длины и нулей — Arrays.test_spec_example_growarray, test_write_to_empty_array_and_extension, test_all_array_locals_start_empty.
5. Многозначный возврат — MultipleReturns (2 и 3 значения, смешанный кортеж, распаковка).
6. Контракты функций/циклов, assert/assume (демонстрация) — BonusRuntimeAsserts на examples/contracts.funny.
7. Рекурсия — Programs.test_recursion (fib(15) = 610, 10! = 3628800).

Отрицательные примеры:

1. Синтаксические ошибки — test_t0.py::SyntaxNegative
2. Ошибки типов — test_t1.py::Semantics.test_type_mismatch_in_assignment_and_ops, test_array_index_and_value_must_be_int, test_condition_must_be_comparison.
3. Модификация параметров и массивов-параметров — Semantics.test_write_to_param_forbidden, test_write_to_array_param_forbidden, test_write_to_param_via_tuple_forbidden.
4. Неверные кортежи и аргументы — Semantics.test_tuple_mismatch, test_arity_and_argument_types, test_unknown_function; test_final.py::NegativeCompile (класс не создаётся, диагностики с позициями).
5. Чтение за границами — Arrays.test_read_out_of_bounds_throws (ArrayIndexOutOfBoundsException, код 2).
6. Запись по отрицательному индексу — Arrays.test_negative_index_write_throws.
7. Деление на 0 — Programs.test_division_by_zero_is_jvm_arithmetic_exception, MultipleReturns.test_exception_inside_callee_propagates.

**5 баллов — Отчёт и оформление** 

## Бонусы

### Runtime assert/assume по флагу

1. С флагом нарушение предиката → исключение; без флага не влияет на выполнение.
2. Реализация: funnyc.py --runtime-asserts → compile_module(runtime_asserts=True) (funny_jvm.py:234) → compile_text(..., asserts='all') → Gen.check (funny_ir.py:200) +
3. BonusRuntimeAsserts — 7 тестов (requires/ensures/assume/assert/invariant, совпадение результатов корректных запусков)



python3 funnyc.py run examples/contracts.funny wrong 3
python3 funnyc.py run examples/contracts.funny wrong 3 --runtime-asserts


python3 funnyc.py run examples/contracts.funny wrong -1
python3 funnyc.py run examples/contracts.funny wrong -1 --runtime-asserts

python3 funnyc.py run examples/contracts.funny abs -2147483648 
python3 funnyc.py run examples/contracts.funny abs -2147483648 --runtime-asserts

### Record/POJO для множественного возврата

1. Реализация: --ret record → Jvm.gen_result_class (funny_jvm.py:53)
2. Тесты: BonusRecordReturns — 7 тестов (функции divide (2 значения), stats (3 значения), mixed (int + int[]).

   python3 funnyc.py compile examples/tuples.funny --ret record -o out_record

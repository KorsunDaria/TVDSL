# funny — компилятор языка Funny в байт-код JVM

Требуется: Python 3 и Java (проверено на Python 3.12 и OpenJDK 21). `jasmin.jar` (ассемблер) лежит в проекте.

```sh
python3 funnyc.py compile examples/loops.funny -o out       # -> out/loops.j и out/loops.class (+ рантайм-классы)
python3 funnyc.py compile examples/loops.funny -o out --no-assemble   # только .j
python3 funnyc.py run examples/loops.funny gcd 12 18        # компиляция + запуск на JVM -> 6
python3 funnyc.py run prog.funny f 1 0                      # исключение JVM -> "EXCEPTION java.lang.ArithmeticException…", код 2
python3 funnyc.py compile examples/demo_error.funny         # ошибки семантики: файл:строка:столбец, код 1


python3 funnyc.py run examples/contracts.funny abs -2147483648 --runtime-asserts   # AssertionError: requires violated…
python3 funnyc.py run examples/tuples.funny stats 7 3 --ret record                # POJO-класс вместо int[]

# IR / CFG / оптимизации
python3 funnyc.py ir examples/loops.funny [--opt const,alg,cse,dce|all|none] [--dot] [--out DIR]

python3 -m unittest discover -s tests -v
```

Коды возврата: 0 — успех; 1 — ошибка компиляции; 2 — исключение JVM при запуске; 3 — сбой ассемблера/рантайма.

## Состав

| Файл                               | Назначение                                                                                                                    |
| -------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `lexer.py`                           | лексер: регулярные выражения → НКА → ДКА → минимизация, `tokenize`                       |
| `funny_parser.py`                    | рекурсивный спуск, AST, обессахаривание `a[i]=v`, восстановление после ошибок |
| `funny_checker.py`                   | семантика:                                                                                                                     |
| `funny_ir.py`                        | TAC-IR, CFG, константы/алгебра/CSE/DCE, живость, раскраска, интерпретатор IR               |
| `funny_jvm.py`, `jasmin_writer.py` | IR → Jasmin (`.j`), ABI, кортежи, record-режим                                                                           |
| `funnyc.py`                          | CLI: `compile`, `run`, `ir`                                                                                                       |
| `REPORT.md`                          | отчёт                                                                                                                              |
| REPORT                                 | пункты заданий → где реализовано                                                                            |

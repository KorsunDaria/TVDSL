#!/bin/sh
# ImmutableIntArray берётся из funny-runtime.jar, здесь собирается только FunnyRunner.
# Компиляция рантайма в каталог $1 (по умолчанию ./build). Нужен JDK (javac) или модуль jdk.compiler.
# Явный -cp: иначе javac сканирует текущий каталог, а нелатинские имена файлов в нём могут сломать сборку
# при не-UTF-8 локали (InvalidPathException).
OUT=${1:-build}
SRC=$(dirname "$0")
mkdir -p "$OUT"
if command -v javac >/dev/null 2>&1; then
  javac -source 8 -target 8 -cp "$OUT" -d "$OUT" "$SRC/FunnyRunner.java"
else
  java -m jdk.compiler/com.sun.tools.javac.Main -source 8 -target 8 -cp "$OUT" -d "$OUT" "$SRC/FunnyRunner.java"
fi

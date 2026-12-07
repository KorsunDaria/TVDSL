.class public final tuples
.super java/lang/Object

.method private <init>()V
    .limit stack 2
    .limit locals 1
    aload 0
    invokespecial java/lang/Object/<init>()V
    return
.end method

.method public static divide(II)Ltuples$divide$Result;
    .limit stack 5
    .limit locals 6
    iconst_0
    istore 2
    iconst_0
    istore 3
    iconst_0
    istore 4
F_entry:
    iload 0
    iload 1
    idiv
    istore 2
    iload 2
    iload 1
    imul
    istore 4
    iload 0
    iload 4
    isub
    istore 3
    new tuples$divide$Result
    dup
    iload 2
    iload 3
    invokespecial tuples$divide$Result/<init>(II)V
    areturn
.end method

.method public static stats(II)Ltuples$stats$Result;
    .limit stack 6
    .limit locals 6
    iconst_0
    istore 2
    iconst_0
    istore 3
    iconst_0
    istore 4
F_entry:
    iload 0
    iload 1
    iadd
    istore 2
    iload 0
    iload 1
    isub
    istore 3
    iload 0
    iload 1
    imul
    istore 4
    new tuples$stats$Result
    dup
    iload 2
    iload 3
    iload 4
    invokespecial tuples$stats$Result/<init>(III)V
    areturn
.end method

.method public static caller(II)Ltuples$caller$Result;
    .limit stack 5
    .limit locals 5
    iconst_0
    istore 2
    iconst_0
    istore 3
F_entry:
    iload 0
    iload 1
    invokestatic tuples/divide(II)Ltuples$divide$Result;
    dup
    getfield tuples$divide$Result/q I
    istore 2
    dup
    getfield tuples$divide$Result/r I
    istore 3
    pop
    iload 2
    iconst_1
    iadd
    istore 2
    new tuples$caller$Result
    dup
    iload 2
    iload 3
    invokespecial tuples$caller$Result/<init>(II)V
    areturn
.end method

.method public static useStats(II)I
    .limit stack 3
    .limit locals 10
    iconst_0
    istore 2
    iconst_0
    istore 3
    iconst_0
    istore 4
    iconst_0
    istore 5
    iconst_0
    istore 6
    iconst_0
    istore 7
    iconst_0
    istore 8
F_entry:
    iload 0
    iload 1
    invokestatic tuples/stats(II)Ltuples$stats$Result;
    dup
    getfield tuples$stats$Result/s I
    istore 3
    dup
    getfield tuples$stats$Result/d I
    istore 4
    dup
    getfield tuples$stats$Result/p I
    istore 5
    pop
    iload 3
    sipush 10000
    imul
    istore 7
    iload 4
    bipush 100
    imul
    istore 8
    iload 7
    iload 8
    iadd
    istore 6
    iload 6
    iload 5
    iadd
    istore 2
    iload 2
    ireturn
.end method

.method public static mixed(ILImmutableIntArray;)Ltuples$mixed$Result;
    .limit stack 5
    .limit locals 5
    iconst_0
    istore 2
    iconst_0
    newarray int
    invokestatic ImmutableIntArray/of([I)LImmutableIntArray;
    astore 3
F_entry:
    iload 0
    iload 0
    iadd
    istore 2
    aload 1
    iconst_0
    iload 0
    invokevirtual ImmutableIntArray/with(II)LImmutableIntArray;
    astore 3
    new tuples$mixed$Result
    dup
    iload 2
    aload 3
    invokespecial tuples$mixed$Result/<init>(ILImmutableIntArray;)V
    areturn
.end method

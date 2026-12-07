.class public final tuples
.super java/lang/Object

.method private <init>()V
    .limit stack 2
    .limit locals 1
    aload 0
    invokespecial java/lang/Object/<init>()V
    return
.end method

.method public static divide(II)[I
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
    iconst_2
    newarray int
    dup
    iconst_0
    iload 2
    iastore
    dup
    iconst_1
    iload 3
    iastore
    areturn
.end method

.method public static stats(II)[I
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
    iconst_3
    newarray int
    dup
    iconst_0
    iload 2
    iastore
    dup
    iconst_1
    iload 3
    iastore
    dup
    iconst_2
    iload 4
    iastore
    areturn
.end method

.method public static caller(II)[I
    .limit stack 5
    .limit locals 5
    iconst_0
    istore 2
    iconst_0
    istore 3
F_entry:
    iload 0
    iload 1
    invokestatic tuples/divide(II)[I
    dup
    iconst_0
    iaload
    istore 2
    dup
    iconst_1
    iaload
    istore 3
    pop
    iload 2
    iconst_1
    iadd
    istore 2
    iconst_2
    newarray int
    dup
    iconst_0
    iload 2
    iastore
    dup
    iconst_1
    iload 3
    iastore
    areturn
.end method

.method public static useStats(II)I
    .limit stack 4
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
    invokestatic tuples/stats(II)[I
    dup
    iconst_0
    iaload
    istore 3
    dup
    iconst_1
    iaload
    istore 4
    dup
    iconst_2
    iaload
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

.method public static mixed(ILImmutableIntArray;)[Ljava/lang/Object;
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
    iconst_2
    anewarray java/lang/Object
    dup
    iconst_0
    iload 2
    invokestatic java/lang/Integer/valueOf(I)Ljava/lang/Integer;
    aastore
    dup
    iconst_1
    aload 3
    aastore
    areturn
.end method

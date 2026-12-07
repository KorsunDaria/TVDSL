.class public final tuples$divide$Result
.super java/lang/Object

.field public final q I
.field public final r I

.method public <init>(II)V
    .limit stack 3
    .limit locals 3
    aload 0
    invokespecial java/lang/Object/<init>()V
    aload 0
    iload 1
    putfield tuples$divide$Result/q I
    aload 0
    iload 2
    putfield tuples$divide$Result/r I
    return
.end method

#!/usr/bin/env python3

import itertools

INT_MIN = -2**31


class Violation(Exception):
    pass


def check(cond, msg):
    if not cond:
        raise Violation(msg)


def abs_fn(x):
    check(x > INT_MIN, "pre")
    y = x if x > 0 else -x
    check(y >= 0 and (y == x or y == -x), f"post: x={x}, y={y}")
    return y


def sum_inv(n, i, s):
    return 0 <= i <= n and 2 * s == i * (i + 1)


def sum_to(n):
    check(n >= 0, "pre")
    s, i = 0, 0
    check(sum_inv(n, i, s), "inv init")
    while i < n:
        v0 = n - i
        check(v0 > 0, "variant > 0")
        i = i + 1
        s = s + i
        check(sum_inv(n, i, s), f"inv preserved: n={n} i={i} s={s}")
        check(0 <= n - i < v0, "variant decreases")
    check(2 * s == n * (n + 1), "post")
    return s


def div_inv(a, b, q, r):
    return a == q * b + r and r >= 0 and b > 0


def divide(a, b):
    check(a >= 0 and b > 0, "pre")
    q, r = 0, a
    check(div_inv(a, b, q, r), "inv init")
    while r >= b:
        v0 = r
        check(v0 > 0, "variant > 0")
        r = r - b
        q = q + 1
        check(div_inv(a, b, q, r), f"inv preserved: a={a} b={b} q={q} r={r}")
        check(0 <= r < v0, "variant decreases")
    check(a == q * b + r and 0 <= r < b, "post")
    return q, r


def max_inv(a, i, m):
    n = len(a)
    return (1 <= i <= n
            and all(a[k] <= m for k in range(0, i))
            and any(a[j] == m for j in range(0, i)))


def max_elem(a):
    check(len(a) > 0, "pre")
    m = a[0]
    i = 1
    check(max_inv(a, i, m), "inv init")
    while i < len(a):
        v0 = len(a) - i
        check(v0 > 0 and 0 <= i < len(a), "variant > 0 / bounds")
        if a[i] > m:
            m = a[i]
        i = i + 1
        check(max_inv(a, i, m), f"inv preserved: a={a} i={i} m={m}")
        check(0 <= len(a) - i < v0, "variant decreases")
    check(all(a[k] <= m for k in range(len(a))) and any(a[j] == m for j in range(len(a))), "post")
    return m


def vc_sum(R=12):
    bad = []
    for n, i, s in itertools.product(range(-R, R), repeat=3):
        if sum_inv(n, i, s) and i < n:
            i2, s2 = i + 1, s + i + 1
            if not sum_inv(n, i2, s2):
                bad.append((n, i, s))
    return bad


def vc_div(R=10):
    bad = []
    for a, b, q, r in itertools.product(range(-R, R), repeat=4):
        if div_inv(a, b, q, r) and r >= b:
            if not div_inv(a, b, q + 1, r - b):
                bad.append((a, b, q, r))
    return bad


def wrong_sum_exit(R=8):
    """I' = 0<=i and 2s=i(i+1) (no i<=n): exit I' and not B must imply Q."""
    for n, i, s in itertools.product(range(0, R), range(0, R), range(0, 60)):
        if 0 <= i and 2 * s == i * (i + 1) and not (i < n) and not (2 * s == n * (n + 1)):
            return (n, i, s)


def wrong_div_exit(R=8):
    """I'' = a=q*b+r and b>0 (no r>=0): exit I'' and r<b must imply 0<=r."""
    for a, b, q, r in itertools.product(range(0, R), range(1, R), range(0, R), range(-R, R)):
        if a == q * b + r and b > 0 and r < b and not (0 <= r):
            return (a, b, q, r)


def main():
    abs_cases = list(range(-50, 51)) + [INT_MAX := 2**31 - 1, INT_MIN + 1]
    for x in abs_cases:
        abs_fn(x)
    print(f"abs:     OK on {len(abs_cases)} inputs; x = -2^31 violates the precondition")
    try:
        # simulate wrap-around of 32-bit -x
        y = ((-INT_MIN + 2**31) % 2**32) - 2**31
        check(y >= 0, f"x=-2^31 without precondition: y={y}")
    except Violation as e:
        print("         counterexample w/o P:", e)

    for n in range(0, 60):
        sum_to(n)
    print("sumTo:   OK for n = 0..59")

    cnt = 0
    for a in range(0, 40):
        for b in range(1, 20):
            divide(a, b)
            cnt += 1
    print(f"divide:  OK on {cnt} (a, b) pairs")

    arrays = [list(t) for L in range(1, 6) for t in itertools.product(range(-2, 3), repeat=L)]
    for arr in arrays:
        max_elem(arr)
    print(f"maxElem: OK on {len(arrays)} arrays (length 1..5, values -2..2)")

    print("VC sumTo  (I and B => wp(body, I)) counterexamples:", len(vc_sum()))
    print("VC divide (I and B => wp(body, I)) counterexamples:", len(vc_div()))
    print("wrong inv sumTo  (no i<=n):", wrong_sum_exit())
    print("wrong inv divide (no r>=0):", wrong_div_exit())


if __name__ == "__main__":
    main()

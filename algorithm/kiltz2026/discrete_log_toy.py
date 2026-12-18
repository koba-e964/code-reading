r"""論文の「零点からパラメータを復元する」部分の小さな厳密モデル。

これは楕円曲線上の離散対数攻撃そのものではない。論文で使われる
\(F(Y,Z)=\prod_i (Y-(m_i\cdot Z)^2)\) という不変化の考え方を、
有限体上の多項式だけで再現する。行列の各行を多項式とみなし、
全行が消える点 x を、F の係数の gcd から復元する。
"""

from __future__ import annotations

from functools import reduce
from typing import Iterable, Sequence

Polynomial = list[int]  # 係数を低次数から並べる


def _normalize(poly: Iterable[int], prime: int) -> Polynomial:
    result = [coefficient % prime for coefficient in poly]
    while len(result) > 1 and result[-1] == 0:
        result.pop()
    return result or [0]


def _add(left: Polynomial, right: Polynomial, prime: int) -> Polynomial:
    size = max(len(left), len(right))
    return _normalize(
        [
            (left[i] if i < len(left) else 0)
            + (right[i] if i < len(right) else 0)
            for i in range(size)
        ],
        prime,
    )


def _mul(left: Polynomial, right: Polynomial, prime: int) -> Polynomial:
    result = [0] * (len(left) + len(right) - 1)
    for i, left_coefficient in enumerate(left):
        for j, right_coefficient in enumerate(right):
            result[i + j] += left_coefficient * right_coefficient
    return _normalize(result, prime)


def _divmod_poly(
    dividend: Polynomial, divisor: Polynomial, prime: int
) -> tuple[Polynomial, Polynomial]:
    dividend = _normalize(dividend, prime)
    divisor = _normalize(divisor, prime)
    if divisor == [0]:
        raise ZeroDivisionError("zero polynomial")
    quotient = [0] * max(1, len(dividend) - len(divisor) + 1)
    remainder = dividend[:]
    inverse = pow(divisor[-1], -1, prime)
    while remainder != [0] and len(remainder) >= len(divisor):
        shift = len(remainder) - len(divisor)
        factor = remainder[-1] * inverse % prime
        quotient[shift] = factor
        for i, coefficient in enumerate(divisor):
            remainder[i + shift] = (remainder[i + shift] - factor * coefficient) % prime
        remainder = _normalize(remainder, prime)
    return _normalize(quotient, prime), remainder


def _gcd_poly(left: Polynomial, right: Polynomial, prime: int) -> Polynomial:
    while _normalize(right, prime) != [0]:
        _, remainder = _divmod_poly(left, right, prime)
        left, right = right, remainder
    left = _normalize(left, prime)
    if left == [0]:
        return left
    scale = pow(left[-1], -1, prime)
    return _normalize([coefficient * scale for coefficient in left], prime)


def _row_as_polynomial(row: Sequence[int], prime: int) -> Polynomial:
    return _normalize(row, prime)


def _theta_polynomial_coefficients(
    matrix: Sequence[Sequence[int]], prime: int
) -> list[Polynomial]:
    """Return coefficients in Y of prod_i (Y - (m_i(X))^2)."""
    coefficients = [[1]]
    for row in matrix:
        row_polynomial = _row_as_polynomial(row, prime)
        square = _mul(row_polynomial, row_polynomial, prime)
        updated = [[0] for _ in range(len(coefficients) + 1)]
        for index, coefficient in enumerate(coefficients):
            updated[index] = _add(
                updated[index],
                [-value for value in _mul(coefficient, square, prime)],
                prime,
            )
            updated[index + 1] = _add(updated[index + 1], coefficient, prime)
        coefficients = updated
    return coefficients


def recover_parameter(matrix: Sequence[Sequence[int]], prime: int) -> tuple[int, Polynomial]:
    """Recover the unique common root of all rows, using the coefficient gcd."""
    if prime < 2:
        raise ValueError("prime must be at least 2")
    if not matrix or any(not row for row in matrix):
        raise ValueError("matrix must be non-empty")

    coefficients = _theta_polynomial_coefficients(matrix, prime)
    common_factor = reduce(
        lambda left, right: _gcd_poly(left, right, prime),
        coefficients[:-1],
    )
    candidates = [
        value
        for value in range(prime)
        if sum(coefficient * value**degree for degree, coefficient in enumerate(common_factor))
        % prime
        == 0
    ]
    if len(candidates) != 1:
        raise ValueError(f"parameter is not unique: {candidates}")
    return candidates[0], common_factor


def _make_example(prime: int, secret: int) -> list[list[int]]:
    """Rows m_i(X)=(X-secret)q_i(X), written in the [1,X,X^2] basis."""
    rows = []
    for q in ([1], [0, 1], [1, 1]):
        rows.append(
            [
                (-secret * q[0]) % prime,
                (q[0] - secret * (q[1] if len(q) > 1 else 0)) % prime,
                (q[1] if len(q) > 1 else 0) % prime,
            ]
        )
    return rows


if __name__ == "__main__":
    prime, secret = 101, 37
    matrix = _make_example(prime, secret)
    recovered, common_factor = recover_parameter(matrix, prime)
    print(f"F_{{{prime}}} の行列: {matrix}")
    print(f"係数の gcd: {common_factor}  (X の低次数から表示)")
    print(f"秘密のパラメータ: {recovered}")
    assert recovered == secret

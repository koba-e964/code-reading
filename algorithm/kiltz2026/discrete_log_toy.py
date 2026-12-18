r"""論文の「零点からパラメータを復元する」部分の小さな厳密モデル。

これは楕円曲線上の離散対数攻撃そのものではない。論文で使われる
\(F(Y,Z)=\prod_i (Y-(m_i\cdot Z)^2)\) という不変化の考え方を、
有限体上の多項式だけで再現する。行列の各行を多項式とみなし、
全行が消える点 x を、F の係数の gcd から復元する。
"""

from __future__ import annotations

from itertools import product
from functools import reduce
from math import gcd
from typing import Iterable, Sequence

Polynomial = list[int]  # 係数を低次数から並べる
Vector = tuple[int, ...]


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


def _canonical_vector(vector: Sequence[int], prime: int) -> Vector:
    """Normalize a nonzero vector to represent a projective class."""
    vector = tuple(coordinate % prime for coordinate in vector)
    for coordinate in vector:
        if coordinate:
            inverse = pow(coordinate, -1, prime)
            return tuple(value * inverse % prime for value in vector)
    raise ValueError("zero vector has no projective representative")


def _dot(left: Sequence[int], right: Sequence[int], prime: int) -> int:
    return sum(a * b for a, b in zip(left, right)) % prime


def _crt_integer(residues: Sequence[int], moduli: Sequence[int]) -> tuple[int, int]:
    """Return the symmetric CRT representative and the combined modulus."""
    if len(residues) != len(moduli) or not residues:
        raise ValueError("residues and moduli must be non-empty and equally sized")
    value, modulus = 0, 1
    for residue, next_modulus in zip(residues, moduli):
        if next_modulus < 2 or gcd(modulus, next_modulus) != 1:
            raise ValueError("moduli must be pairwise coprime integers >= 2")
        residue %= next_modulus
        step = (residue - value) * pow(modulus, -1, next_modulus)
        value += modulus * (step % next_modulus)
        modulus *= next_modulus
        value %= modulus
    if value > modulus // 2:
        value -= modulus
    return value, modulus


def crt_theta_coefficients(
    coefficients_by_prime: Sequence[Sequence[Polynomial]],
    primes: Sequence[int],
    coefficient_bound: int | None = None,
) -> list[Polynomial]:
    """Reconstruct integer coefficients of F from several small primes.

    ``coefficient_bound`` is required for a uniqueness guarantee: the product
    of the moduli must exceed twice this bound. Missing high-degree terms are
    treated as zero. The returned coefficients use the same low-degree-first
    representation as ``_theta_polynomial_coefficients``.
    """
    if len(coefficients_by_prime) != len(primes) or not primes:
        raise ValueError("one coefficient table is required per prime")
    if coefficient_bound is not None and coefficient_bound < 0:
        raise ValueError("coefficient_bound must be non-negative")
    if coefficient_bound is not None:
        modulus_product = 1
        for prime in primes:
            modulus_product *= prime
        if modulus_product <= 2 * coefficient_bound:
            raise ValueError("combined modulus is too small for the coefficient bound")

    y_degree = max(len(table) for table in coefficients_by_prime)
    x_degree = max(
        (len(polynomial) for table in coefficients_by_prime for polynomial in table),
        default=1,
    )
    reconstructed: list[Polynomial] = []
    for y_index in range(y_degree):
        polynomial: Polynomial = []
        for x_index in range(x_degree):
            residues = [
                table[y_index][x_index] if y_index < len(table) and x_index < len(table[y_index]) else 0
                for table in coefficients_by_prime
            ]
            value, _ = _crt_integer(residues, primes)
            if coefficient_bound is not None and abs(value) > coefficient_bound:
                raise ValueError("coefficient is outside the supplied bound")
            polynomial.append(value)
        while len(polynomial) > 1 and polynomial[-1] == 0:
            polynomial.pop()
        reconstructed.append(polynomial or [0])
    while len(reconstructed) > 1 and reconstructed[-1] == [0]:
        reconstructed.pop()
    return reconstructed


def recover_parameter_from_coefficients(
    coefficients: Sequence[Polynomial], prime: int
) -> tuple[int, Polynomial]:
    """Recover the unique parameter from an already constructed F."""
    if not coefficients or len(coefficients) < 2:
        raise ValueError("F must have at least one non-leading coefficient")
    common_factor = reduce(
        lambda left, right: _gcd_poly(left, right, prime),
        [
            _normalize(
                [coefficient % prime for coefficient in polynomial], prime
            )
            for polynomial in coefficients[:-1]
        ],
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


def zero_locus(matrix: Sequence[Sequence[int]], prime: int) -> set[Vector]:
    """Enumerate the toy zero locus ``{z | exists i: m_i dot z = 0}``."""
    if not matrix or any(not row for row in matrix):
        raise ValueError("matrix must be non-empty")
    dimension = len(matrix[0])
    if any(len(row) != dimension for row in matrix):
        raise ValueError("matrix rows must have the same dimension")
    return {
        point
        for point in product(range(prime), repeat=dimension)
        if any(_dot(row, point, prime) == 0 for row in matrix)
    }


def recover_hyperplane_normals(
    locus: set[Vector], prime: int, dimension: int, number_of_hyperplanes: int
) -> list[Vector]:
    """Recover projective hyperplane normals from a small enumerated union.

    The result is unique only up to nonzero scalar multiplication and order.
    This is deliberately brute force: it is the finite-field analogue of the
    paper's small-prime experiment, not its large-scale theta-function step.
    """
    if dimension < 1 or number_of_hyperplanes < 1:
        raise ValueError("dimension and number_of_hyperplanes must be positive")
    points = {
        tuple(coordinate % prime for coordinate in point) for point in locus
    }
    if any(len(point) != dimension for point in points):
        raise ValueError("locus points must have the requested dimension")

    candidates: list[tuple[Vector, set[Vector]]] = []
    for normal in product(range(prime), repeat=dimension):
        if not any(normal):
            continue
        representative = _canonical_vector(normal, prime)
        if representative != normal:
            continue
        hyperplane = {
            point
            for point in product(range(prime), repeat=dimension)
            if _dot(representative, point, prime) == 0
        }
        if hyperplane <= points:
            candidates.append((representative, hyperplane))

    by_point = {
        point: [candidate for candidate in candidates if point in candidate[1]]
        for point in points
    }

    def search(chosen: list[tuple[Vector, set[Vector]]], covered: set[Vector]):
        if len(chosen) == number_of_hyperplanes:
            return chosen if covered == points else None
        uncovered = points - covered
        if not uncovered:
            return None
        point = min(uncovered, key=lambda value: len(by_point[value]))
        for candidate in by_point[point]:
            if candidate in chosen:
                continue
            result = search(chosen + [candidate], covered | candidate[1])
            if result is not None:
                return result
        return None

    result = search([], set())
    if result is None:
        raise ValueError("could not recover the requested hyperplanes")
    return sorted(normal for normal, _ in result)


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

    return recover_parameter_from_coefficients(
        _theta_polynomial_coefficients(matrix, prime), prime
    )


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


def _make_crt_example() -> list[list[int]]:
    """Use rows with a common integer normalization and root one."""
    return [[1, -1, 0], [0, 1, -1], [1, 0, -1]]


def recover_parameter_via_zero_loci_and_crt(
    matrix: Sequence[Sequence[int]],
    primes: Sequence[int],
    target_prime: int,
    coefficient_bound: int,
) -> tuple[int, Polynomial]:
    """Run zero-locus recovery, CRT reconstruction, and gcd extraction.

    The input rows must use a common integer normalization. In this toy model
    that means the first nonzero coefficient of each row is one; otherwise the
    projective scaling ambiguity makes coefficient-wise CRT ill-defined.
    """
    tables = []
    for prime in primes:
        reduced_matrix = [
            [coefficient % prime for coefficient in row] for row in matrix
        ]
        normals = recover_hyperplane_normals(
            zero_locus(reduced_matrix, prime), prime, len(matrix[0]), len(matrix)
        )
        tables.append(_theta_polynomial_coefficients(normals, prime))
    coefficients = crt_theta_coefficients(tables, primes, coefficient_bound)
    return recover_parameter_from_coefficients(coefficients, target_prime)


if __name__ == "__main__":
    prime, secret = 5, 2
    matrix = _make_example(prime, secret)
    locus = zero_locus(matrix, prime)
    normals = recover_hyperplane_normals(locus, prime, 3, len(matrix))
    recovered, common_factor = recover_parameter(normals, prime)
    print(f"F_{{{prime}}} の行列: {matrix}")
    print(f"零点集合の大きさ: {len(locus)}")
    print(f"復元した法線（スカラー倍を正規化）: {normals}")
    print(f"係数の gcd: {common_factor}  (X の低次数から表示)")
    print(f"秘密のパラメータ: {recovered}")
    assert recovered == secret

import unittest

from discrete_log_toy import (
    _canonical_vector,
    _make_crt_example,
    _make_example,
    _theta_polynomial_coefficients,
    crt_theta_coefficients,
    recover_hyperplane_normals,
    recover_parameter,
    recover_parameter_via_zero_loci_and_crt,
    zero_locus,
)


class RecoverParameterTest(unittest.TestCase):
    def test_recovers_the_unique_common_root(self) -> None:
        matrix = _make_example(101, 37)
        recovered, common_factor = recover_parameter(matrix, 101)
        self.assertEqual(recovered, 37)
        self.assertEqual(common_factor, [56, 27, 1])

    def test_recovers_normals_from_the_zero_locus(self) -> None:
        matrix = _make_example(5, 2)
        locus = zero_locus(matrix, 5)
        normals = recover_hyperplane_normals(locus, 5, 3, len(matrix))
        expected = sorted(_canonical_vector(row, 5) for row in matrix)
        self.assertEqual(normals, expected)

    def test_reconstructs_theta_coefficients_with_crt(self) -> None:
        integer_matrix = _make_crt_example()
        primes = [101, 103, 107, 109]
        tables = [
            _theta_polynomial_coefficients(
                [[entry % prime for entry in row] for row in integer_matrix], prime
            )
            for prime in primes
        ]
        reconstructed = crt_theta_coefficients(tables, primes, coefficient_bound=1_000_000)
        expected = _theta_polynomial_coefficients(integer_matrix, 1_000_003)
        self.assertEqual(
            [[value % 1_000_003 for value in polynomial] for polynomial in reconstructed],
            expected,
        )

    def test_runs_the_complete_toy_pipeline(self) -> None:
        recovered, common_factor = recover_parameter_via_zero_loci_and_crt(
            _make_crt_example(), [5, 7, 11, 13, 17], 19, 1_000
        )
        self.assertEqual(recovered, 1)
        self.assertEqual(common_factor, [1, 17, 1])


if __name__ == "__main__":
    unittest.main()

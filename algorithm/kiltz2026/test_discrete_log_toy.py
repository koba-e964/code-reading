import unittest

from discrete_log_toy import (
    _canonical_vector,
    _make_example,
    recover_hyperplane_normals,
    recover_parameter,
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


if __name__ == "__main__":
    unittest.main()

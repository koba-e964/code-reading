import unittest

from discrete_log_toy import _make_example, recover_parameter


class RecoverParameterTest(unittest.TestCase):
    def test_recovers_the_unique_common_root(self) -> None:
        matrix = _make_example(101, 37)
        recovered, common_factor = recover_parameter(matrix, 101)
        self.assertEqual(recovered, 37)
        self.assertEqual(common_factor, [56, 27, 1])


if __name__ == "__main__":
    unittest.main()

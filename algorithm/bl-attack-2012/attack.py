from dataclasses import dataclass
from hashlib import blake2b
from random import Random
from statistics import mean

# 群の定義
N = 1009
P = 10091


@dataclass(frozen=True, slots=True)
class GroupElem:
    """An element of the order-N multiplicative subgroup modulo P."""

    value: int

    def __post_init__(self) -> None:
        if not isinstance(self.value, int):
            raise TypeError("GroupElem value must be an integer")
        value = self.value % P
        if pow(value, N, P) != 1:
            raise ValueError("Value is not in the order-N subgroup")
        object.__setattr__(self, "value", value)

    def __mul__(self, other: "GroupElem") -> "GroupElem":
        if not isinstance(other, GroupElem):
            return NotImplemented
        return GroupElem(self.value * other.value)

    def __pow__(self, exponent: int) -> "GroupElem":
        if not isinstance(exponent, int):
            return NotImplemented
        return GroupElem(pow(self.value, exponent % N, P))

    def __truediv__(self, other: "GroupElem") -> "GroupElem":
        if not isinstance(other, GroupElem):
            return NotImplemented
        return self * other**-1

    def __str__(self) -> str:
        return str(self.value)


G = GroupElem(1024)

# 実験パラメータ
M = 10  # テーブルサイズ
L = 10  # 目標平均歩行長
R = 20  # ジャンプの種類

rng = Random(42)

assert G**N == GroupElem(1) and G != GroupElem(1)

# r-adding walk のジャンプ
s = [rng.randrange(1, N) for _ in range(R)]
jumps = [G**a for a in s]


def tags(x: GroupElem) -> tuple[int, int]:
    """群要素から決定論的な擬似乱数を生成"""
    h = blake2b(str(x).encode(), digest_size=16).digest()
    return (int.from_bytes(h[:8], "big"), int.from_bytes(h[8:], "big"))


def walk(x: GroupElem) -> tuple[GroupElem | None, int, list[GroupElem]]:
    """Distinguished point まで歩く"""
    offset = 0
    path = [x]

    for t in range(8 * L + 1):
        a, b = tags(x)

        # Distinguished point の判定
        if b % L == 0:
            return x, offset, path

        # 閉路などへの対策
        if t == 8 * L:
            break

        # 次の点へ移動
        i = a % R
        x = x * jumps[i]

        # 離散対数の変化量を記録
        offset = (offset + s[i]) % N

        path.append(x)

    return None, offset, path


def precompute() -> tuple[dict[GroupElem, int], set[GroupElem], int]:
    table: dict[GroupElem, int] = {}
    visited: set[GroupElem] = set()
    cost = 0

    for _ in range(10000):
        a = rng.randrange(N)

        # 離散対数が既知の点から出発
        x = G**a

        d, delta, path = walk(x)
        cost += len(path) - 1

        if d is not None:
            # 終点とその離散対数だけ保存
            table[d] = (a + delta) % N

            # 観察用。本来は保存不要
            visited.update(path)

        if len(table) == M:
            return table, visited, cost

    raise RuntimeError("Too few distinguished points")


def query(
    h: GroupElem, table: dict[GroupElem, int]
) -> tuple[int, int, int, list[GroupElem]]:
    cost = 0

    for attempt in range(1, 10001):
        b = rng.randrange(N)

        # 離散対数が未知の点から出発
        x = h * G**b

        d, delta, path = walk(x)
        cost += len(path) - 1

        if d is not None and d in table:
            k = (table[d] - b - delta) % N

            # 正しさの検証
            assert G**k == h

            return k, cost, attempt, path

    raise RuntimeError("Query limit reached")


# -------- 実験 --------


def main() -> None:
    table, visited, pre_cost = precompute()

    # 全群要素を調べ、実際のカバー範囲を測定
    covered = {G**a for a in range(N) if walk(G**a)[0] in table}

    print("Stored endpoints:", len(table))
    print("Precomputation steps:", pre_cost)
    print("Visited points:", len(visited))
    print("Covered starting points:", len(covered))
    print("Coverage outside visited:", len(covered - visited))

    # 1回のクエリ
    k = rng.randrange(N)
    h = G**k

    answer, cost, attempts, path = query(h, table)

    assert answer == k

    print("Secret:", k)
    print("Answer:", answer)
    print("Query steps:", cost)
    print("Attempts:", attempts)
    print("Successful path:", path)

    # 200回のクエリ
    costs = []

    for _ in range(200):
        k = rng.randrange(N)
        answer, cost, _, _ = query(G**k, table)
        assert answer == k
        costs.append(cost)

    print("Average query steps:", mean(costs))


if __name__ == "__main__":
    main()

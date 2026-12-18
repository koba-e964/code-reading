# 論文の復元部分の小さな実装

- 目的　リンク先で説明された「零点から秘密パラメータを復元する」構成を、有限体上の多項式で厳密に試す。
- 現在の状況　完了。`algorithm/kiltz2026/discrete_log_toy.py` に、有限体上の零点集合の全列挙、零点集合を構成する超平面法線の復元、`F(Y,Z)=∏(Y-(m_i·Z)^2)` の係数計算、係数 gcd、有限体上の根探索を実装した。論文全体の楕円曲線離散対数攻撃やテータ関数の高速化を実装したものではない。
- 小例　`F_5^3` の零点集合65点から3つの超平面法線を復元し、秘密値2を復元。従来の `F_101` 上の秘密値37の例も維持。
- 検証　`python3 discrete_log_toy.py`、`python3 -m unittest test_discrete_log_toy.py`（`algorithm/kiltz2026/` で実行）、`F_5^3/F_7^3/F_11^3` の全33値、`python3 -m py_compile ...`、`git diff --check`、`pre-commit run --all-files` が成功。
- 成果物　`algorithm/kiltz2026/discrete_log_toy.py`、`algorithm/kiltz2026/test_discrete_log_toy.py`。
- 次の行動　複数の小さい素数で得た多項式を中国剰余定理で統合する実装。
- ユーザーへの依頼　対応不要。
- 最終更新日時　2026-12-18 JST

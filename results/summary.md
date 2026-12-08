# AI対戦シミュレーション結果

- 合計 20000 試合 / 1組み合わせ 2000 戦 / 所要 21 秒（939 試合/秒）
- 先攻勝率（全体）: 68.9%

## AI別の総合勝率

| AI | 勝率 | 95%信頼区間 | 試合数 |
|---|---|---|---|
| greedy_control | 56.6% | 55.5%〜57.7% | 8000 |
| greedy_balanced | 56.2% | 55.1%〜57.3% | 8000 |
| greedy_aggro | 49.4% | 48.3%〜50.4% | 8000 |
| rule_control | 46.9% | 45.9%〜48.0% | 8000 |
| rule_aggro | 40.9% | 39.8%〜42.0% | 8000 |

## 組み合わせ別（A側の勝率）

| A（AI / デッキ） | B（AI / デッキ） | A勝率 | 95%信頼区間 | A先攻時 | A後攻時 | 平均ターン |
|---|---|---|---|---|---|---|
| greedy_aggro / midrange | greedy_balanced / midrange | 45.3% | 43.1%〜47.5% | 66.9% | 23.7% | 17.0 |
| greedy_aggro / midrange | greedy_control / midrange | 46.5% | 44.3%〜48.7% | 71.5% | 21.5% | 18.9 |
| greedy_balanced / midrange | greedy_control / midrange | 50.0% | 47.8%〜52.1% | 74.6% | 25.3% | 19.6 |
| rule_aggro / midrange | greedy_aggro / midrange | 45.9% | 43.7%〜48.1% | 61.7% | 30.1% | 15.7 |
| rule_aggro / midrange | greedy_balanced / midrange | 38.2% | 36.1%〜40.4% | 54.2% | 22.3% | 16.9 |
| rule_aggro / midrange | greedy_control / midrange | 36.5% | 34.5%〜38.7% | 54.0% | 19.1% | 18.1 |
| rule_aggro / midrange | rule_control / midrange | 42.8% | 40.6%〜45.0% | 54.6% | 31.0% | 18.3 |
| rule_control / midrange | greedy_aggro / midrange | 48.5% | 46.3%〜50.7% | 67.2% | 29.8% | 18.9 |
| rule_control / midrange | greedy_balanced / midrange | 41.6% | 39.5%〜43.8% | 61.0% | 22.3% | 19.5 |
| rule_control / midrange | greedy_control / midrange | 40.5% | 38.3%〜42.6% | 59.1% | 21.8% | 20.7 |

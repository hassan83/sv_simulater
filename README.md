# svsim — シャドウバース ワールズビヨンド風 AI対戦シミュレーター

画面なしでAI同士を大量に対戦させ、プレイ方針ごとの勝率を集計する研究用ツールです。
並列実行に対応していて、2コアでおよそ1,000試合/秒出ます。

> 非公式の自作シミュレーターです。公式クライアントは操作しません。
> カードはすべて架空のもので、実際のカード性能は再現していません。

## 動作環境

Python 3.10以上。外部ライブラリは不要で、Windows / Mac / Linux で動きます。
Windowsでは `python` を `py` に置き換えても実行できます。

## 使い方

```bash
python run.py                                  # 全AI総当たり（ミッドレンジ同型）、各組1000戦
python run.py --games 10000 --workers 8        # 試合数と並列数を指定
python run.py --agents greedy_aggro greedy_control --deck-a aggro --deck-b control
python run.py --all-decks --games 2000         # 全デッキの組み合わせ × 全AI
python test_rules.py                           # ルールのテスト
```

結果は `results/` に出ます。

| ファイル | 中身 |
|---|---|
| `summary.md` | AI別の総合勝率、組み合わせ別の勝率（95%信頼区間、先攻・後攻別、平均ターン） |
| `summary.csv` | 上の表のCSV版 |
| `games.csv` | 1試合ごとの生データ（シード、先攻、勝者、ターン数、残り体力、進化・超進化の回数） |

シードは固定なので、同じ引数で回せば同じ結果が出ます（`--seed` で変更できます）。
先攻と後攻は試合ごとに入れ替わります。

## 再現しているルール

- リーダー体力20、PP最大10、盤面5体、手札上限9、デッキ40枚、初期手札4枚＋マリガン
- 進化: EP2。先攻5ターン目、後攻4ターン目から。+2/+2と突進
- 超進化: SEP2。先攻7ターン目、後攻6ターン目から。+3/+3と突進。自分のターン中はダメージを受けず、能力で破壊されない。相手フォロワーを攻撃で倒すと相手リーダーに1ダメージ
- 進化と超進化は合わせて1ターン1回
- エクストラPP: 後攻のみ。5ターン目までに1回、6ターン目以降に1回
- キーワード: 守護、疾走、突進、必殺、ドレイン
- ファンファーレ、進化時、超進化時、ラストワード、スペル（ダメージ、破壊、回復、ドロー、バフ、召喚）

アミュレット、クレスト、アクト、エンハンス、クラス固有の仕組みはまだありません。

## AI（プレイ方針）

| 名前 | 内容 |
|---|---|
| `random` | 合法手からランダム（基準用） |
| `rule_aggro` | 高コストから出す → 進化 → とにかく顔 |
| `rule_control` | 出す → 進化 → 有利トレード優先 → 顔 |
| `greedy_aggro` | 全候補手を試して評価値が最大の手を選ぶ。顔へのダメージを重視 |
| `greedy_balanced` | 同上。バランス型 |
| `greedy_control` | 同上。盤面と自分の体力を重視 |

greedy系の方針は `agents.py` の `STYLES` の重みで決まります。新しい方針を追加するには、重みのセットを1つ足すだけです。

```python
STYLES["my_style"] = dict(face=1.5, life=0.5, board=1.2, hand=0.4, ep=0.3, threat=0.6)
```

足した方針は `--agents greedy_my_style` で使えます。

## カードとデッキの追加

- `data/cards.json`: カード定義。効果は `{"type": "damage", "target": "enemy_follower", "amount": 3}` のような形で書きます
  - type: `damage` / `destroy` / `heal` / `draw` / `buff` / `summon` / `keyword`
  - target: `enemy_follower`・`any_enemy`・`own_follower`（AIが対象を選ぶ）、`enemy_leader`、`all_enemy_followers`、`all_followers`、`random_enemy_follower`、`self`、`all_own_followers`
- `data/decks.json`: デッキ（カードIDと枚数）。40枚になっていないと警告が出ます

## ファイル構成

```
engine.py      ルールと対戦処理
agents.py      AI
run.py         総当たり実行と集計
test_rules.py  ルールのテスト
data/          カードとデッキ
```

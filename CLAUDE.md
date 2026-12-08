# sv_simulater 共同作業ルール

複数人（それぞれのClaude）で同じリポジトリを触るためのルールです。

## 作業の進め方

- main に直接プッシュしない。作業ごとにブランチを切る（例: `feature/add-cards-dragon`、`ai/new-style`）
- 変更はプルリクエストで main に入れる。マージ前に `python test_rules.py` が通ることを確認する
- 作業を始める前に `git pull` で main を最新にしてからブランチを切る
- ルール（engine.py）を変えたら、test_rules.py にテストを足す

## 環境

- Python 3.10以上、外部ライブラリなし（標準ライブラリのみ）
- Windows / Mac / Linux で動く。Windowsでは `python` の代わりに `py` でも可
- ファイルの読み書きは必ず `encoding="utf-8"` を指定する（Windowsの既定はcp932のため）
- 改行コードの差分を出さないよう、.gitattributes で LF に揃えている

## 結果の扱い

- results/games.csv はサイズが大きいのでコミットしない（.gitignore 済み）
- 実験結果を共有するときは、実行したコマンド（--games、--seed など）を summary.md と一緒に残す
- 試合数の目安: 勝率差を±2%で見たいなら1組み合わせ2,000戦以上

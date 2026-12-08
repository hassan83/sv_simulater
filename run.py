"""AI同士の総当たり対戦を大量に回して集計する

例:
  python run.py                                   # 全AI総当たり、ミッドレンジ同型、各組1000戦
  python run.py --games 5000 --workers 8
  python run.py --agents greedy_aggro greedy_control --deck-a aggro --deck-b control
  python run.py --all-decks --games 2000          # デッキの全組み合わせ × AIの全組み合わせ

出力（--out のフォルダ）:
  games.csv    1試合ごとの生データ
  summary.csv  組み合わせごとの集計
  summary.md   勝率表（95%信頼区間つき）
"""
from __future__ import annotations
import argparse, csv, itertools, json, math, os, sys, time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from engine import CardDef, play_game  # noqa: E402
from agents import ALL_AGENTS, make_agent  # noqa: E402


def load_data(cards_path, decks_path):
    with open(cards_path, encoding="utf-8") as f:
        cards = {d["id"]: CardDef(d) for d in json.load(f)}
    with open(decks_path, encoding="utf-8") as f:
        raw = json.load(f)
    decks = {}
    for key, d in raw.items():
        lst = []
        for cid, n in d["cards"].items():
            if cid not in cards:
                raise SystemExit(f"デッキ {key} に未登録のカード: {cid}")
            lst += [cid] * n
        if len(lst) != 40:
            print(f"注意: デッキ {key} は {len(lst)} 枚です（本来40枚）", file=sys.stderr)
        decks[key] = lst
    return cards, decks


_CARDS = None
_DECKS = None


def _init(cards_path, decks_path):
    global _CARDS, _DECKS
    _CARDS, _DECKS = load_data(cards_path, decks_path)


def _run_batch(job):
    """job = (agentA, deckA, agentB, deckB, seeds) → 結果リスト"""
    a_name, a_deck, b_name, b_deck, seeds = job
    out = []
    for s in seeds:
        first = s % 2  # 先攻後攻を交互に入れ替えて公平にする
        r = play_game(_CARDS, _DECKS[a_deck], _DECKS[b_deck],
                      make_agent(a_name), make_agent(b_name), seed=s, first=first)
        out.append((a_name, a_deck, b_name, b_deck, s, r))
    return out


def wilson(k, n, z=1.96):
    """勝率の95%信頼区間（Wilson法）"""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, (c - m) / d), min(1.0, (c + m) / d))


def main():
    # Windowsのコンソール（cp932）でも表示で落ちないようにする
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="シャドバWB風 AI対戦シミュレーター")
    ap.add_argument("--agents", nargs="+", default=ALL_AGENTS, help=f"使うAI（{', '.join(ALL_AGENTS)}）")
    ap.add_argument("--deck-a", default="midrange")
    ap.add_argument("--deck-b", default=None, help="省略時はデッキAと同型")
    ap.add_argument("--all-decks", action="store_true", help="登録デッキの全組み合わせで回す")
    ap.add_argument("--games", type=int, default=1000, help="1組み合わせあたりの試合数")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--self-play", action="store_true", help="同じAI同士の対戦も含める")
    ap.add_argument("--cards", default=os.path.join(HERE, "data", "cards.json"))
    ap.add_argument("--decks", default=os.path.join(HERE, "data", "decks.json"))
    ap.add_argument("--out", default=os.path.join(HERE, "results"))
    args = ap.parse_args()

    _, decks = load_data(args.cards, args.decks)
    if args.all_decks:
        deck_pairs = list(itertools.combinations_with_replacement(sorted(decks), 2))
    else:
        deck_pairs = [(args.deck_a, args.deck_b or args.deck_a)]

    if args.self_play:
        agent_pairs = list(itertools.combinations_with_replacement(args.agents, 2))
    else:
        agent_pairs = list(itertools.combinations(args.agents, 2))

    # 組み合わせ（AI×デッキ）。デッキが違う場合はAIの持ち替えも行う
    matchups = []
    for da, db in deck_pairs:
        for a, b in agent_pairs:
            matchups.append((a, da, b, db))
            if da != db and a != b:
                matchups.append((b, da, a, db))

    chunk = 50
    jobs = []
    base = args.seed * 10_000_000
    for mi, (a, da, b, db) in enumerate(matchups):
        seeds = [base + mi * 100_000 + i for i in range(args.games)]
        for k in range(0, len(seeds), chunk):
            jobs.append((a, da, b, db, seeds[k:k + chunk]))

    total = len(matchups) * args.games
    print(f"組み合わせ {len(matchups)} 通り × {args.games} 戦 = 合計 {total} 試合（{args.workers} 並列）")
    os.makedirs(args.out, exist_ok=True)
    t0 = time.time()
    rows = []
    done = 0
    with ProcessPoolExecutor(max_workers=args.workers, initializer=_init,
                             initargs=(args.cards, args.decks)) as ex:
        for res in ex.map(_run_batch, jobs):
            rows.extend(res)
            done += len(res)
            if done % max(1, total // 10) < chunk:
                el = time.time() - t0
                print(f"  {done}/{total} 試合  {el:.0f}秒経過  {done / el:.0f}試合/秒")
    elapsed = time.time() - t0

    # ---- 生データ ----
    with open(os.path.join(args.out, "games.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["agent_a", "deck_a", "agent_b", "deck_b", "seed", "first", "winner",
                    "turns", "hp_a", "hp_b", "evolves_a", "evolves_b", "supers_a", "supers_b"])
        for a, da, b, db, s, r in rows:
            win = {0: "A", 1: "B", None: "draw"}[r["winner"]]
            w.writerow([a, da, b, db, s, "A" if r["first"] == 0 else "B", win, r["turns"],
                        r["hp"][0], r["hp"][1], r["evolves"][0], r["evolves"][1],
                        r["supers"][0], r["supers"][1]])

    # ---- 集計 ----
    agg = defaultdict(lambda: dict(n=0, a=0, b=0, draw=0, a_first_n=0, a_first_w=0,
                                   a_second_n=0, a_second_w=0, turns=0))
    overall = defaultdict(lambda: [0, 0])  # AIごとの [勝ち, 試合]
    first_total = [0, 0]
    for a, da, b, db, s, r in rows:
        x = agg[(a, da, b, db)]
        x["n"] += 1
        x["turns"] += r["turns"]
        if r["winner"] == 0:
            x["a"] += 1
        elif r["winner"] == 1:
            x["b"] += 1
        else:
            x["draw"] += 1
        if r["first"] == 0:
            x["a_first_n"] += 1; x["a_first_w"] += r["winner"] == 0
        else:
            x["a_second_n"] += 1; x["a_second_w"] += r["winner"] == 0
        if a != b:
            overall[a][1] += 1; overall[b][1] += 1
            if r["winner"] == 0:
                overall[a][0] += 1
            elif r["winner"] == 1:
                overall[b][0] += 1
        if r["winner"] is not None:
            first_total[1] += 1
            first_total[0] += r["winner"] == r["first"]

    with open(os.path.join(args.out, "summary.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["agent_a", "deck_a", "agent_b", "deck_b", "games", "a_win_rate", "ci95_low",
                    "ci95_high", "draws", "a_win_rate_first", "a_win_rate_second", "avg_turns"])
        for (a, da, b, db), x in sorted(agg.items()):
            lo, hi = wilson(x["a"], x["n"])
            w.writerow([a, da, b, db, x["n"], round(x["a"] / x["n"], 4), round(lo, 4), round(hi, 4),
                        x["draw"], round(x["a_first_w"] / max(1, x["a_first_n"]), 4),
                        round(x["a_second_w"] / max(1, x["a_second_n"]), 4),
                        round(x["turns"] / x["n"], 2)])

    lines = [f"# AI対戦シミュレーション結果", "",
             f"- 合計 {total} 試合 / 1組み合わせ {args.games} 戦 / 所要 {elapsed:.0f} 秒（{total / elapsed:.0f} 試合/秒）",
             f"- 先攻勝率（全体）: {first_total[0] / max(1, first_total[1]):.1%}", ""]
    if overall:
        lines += ["## AI別の総合勝率", "", "| AI | 勝率 | 95%信頼区間 | 試合数 |", "|---|---|---|---|"]
        for name, (k, n) in sorted(overall.items(), key=lambda kv: -kv[1][0] / max(1, kv[1][1])):
            lo, hi = wilson(k, n)
            lines.append(f"| {name} | {k / n:.1%} | {lo:.1%} - {hi:.1%} | {n} |")
        lines.append("")
    lines += ["## 組み合わせ別（A側の勝率）", "",
              "| A（AI / デッキ） | B（AI / デッキ） | A勝率 | 95%信頼区間 | A先攻時 | A後攻時 | 平均ターン |",
              "|---|---|---|---|---|---|---|"]
    for (a, da, b, db), x in sorted(agg.items()):
        lo, hi = wilson(x["a"], x["n"])
        lines.append(f"| {a} / {da} | {b} / {db} | {x['a'] / x['n']:.1%} | {lo:.1%} - {hi:.1%} | "
                     f"{x['a_first_w'] / max(1, x['a_first_n']):.1%} | {x['a_second_w'] / max(1, x['a_second_n']):.1%} | "
                     f"{x['turns'] / x['n']:.1f} |")
    md = "\n".join(lines) + "\n"
    with open(os.path.join(args.out, "summary.md"), "w", encoding="utf-8") as f:
        f.write(md)
    print()
    print(md)


if __name__ == "__main__":
    main()

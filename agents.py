"""AIのプレイ方針

- RandomAgent      : 合法手からランダム（基準用）
- RuleAgent        : 単純なルールベース（aggro=顔を殴る / control=盤面処理優先）
- GreedyAgent      : 1手ずつ全候補を試し、評価関数が最も高くなる手を選ぶ
                     評価の重み（STYLES）を変えるとプレイ方針が変わる
"""
from __future__ import annotations
import random
from engine import END, LEADER_HP

KW_VALUE = {"ward": 1.5, "storm": 1.0, "rush": 0.5, "bane": 2.0, "drain": 1.0}


def follower_value(f):
    v = f.atk + f.hp * 0.9
    for k in f.kw:
        v += KW_VALUE.get(k, 0)
    if f.super_evolved:
        v += 1.5
    return v


def default_mulligan(hand):
    """コスト4以上は戻す"""
    return {i for i, c in enumerate(hand) if c.cost >= 4}


class Agent:
    name = "base"

    def mulligan(self, hand):
        return default_mulligan(hand)

    def choose(self, g, acts):
        raise NotImplementedError

    def take_turn(self, g):
        me = g.current
        for _ in range(60):  # 無限ループ防止
            if g.winner is not None or g.current != me:
                return
            acts = g.legal_actions()
            a = self.choose(g, acts)
            g.step(a)
            if a == END:
                return
        if g.winner is None and g.current == me:
            g.step(END)


class RandomAgent(Agent):
    name = "random"

    def __init__(self, seed=None):
        self.rng = random.Random(seed)

    def choose(self, g, acts):
        # ターン終了ばかり引かないよう、他の手があれば終了は低確率
        non_end = [a for a in acts if a != END]
        if non_end and self.rng.random() < 0.9:
            return self.rng.choice(non_end)
        return END


class RuleAgent(Agent):
    """aggro: 高コストから出す→進化→顔 / control: 出す→進化→有利トレード→顔"""

    def __init__(self, style="aggro"):
        self.style = style
        self.name = f"rule_{style}"

    def choose(self, g, acts):
        p, o = g.me(), g.opp()
        plays = [a for a in acts if a[0] == "play"]
        if plays:
            def play_key(a):
                c = p.hand[a[1]]
                t = a[2]
                tscore = 0
                if t is not None and t >= 0 and t < len(o.board):
                    tscore = follower_value(o.board[t])  # 強い相手を狙う
                if t == -1:
                    tscore = 3 if self.style == "aggro" else 0
                return (c.cost, tscore)
            return max(plays, key=play_key)
        evos = [a for a in acts if a[0] == "evolve"]
        if evos:
            # 超進化を優先、攻撃力の高いフォロワーを進化
            return max(evos, key=lambda a: (a[2], p.board[a[1]].atk))
        attacks = [a for a in acts if a[0] == "attack"]
        face = [a for a in attacks if a[2] == -1]
        trades = [a for a in attacks if a[2] != -1]
        # リーサルなら顔
        if face and sum(p.board[a[1]].atk for a in face) >= o.hp:
            return face[0]
        if self.style == "aggro":
            # 守護で顔に行けない時だけ処理
            if face:
                return face[0]
            if trades:
                return self._best_trade(p, o, trades, allow_bad=True)
        else:
            good = [a for a in trades if self._trade_ok(p, o, a)]
            if good:
                return self._best_trade(p, o, good, allow_bad=False)
            if trades and not face:
                return self._best_trade(p, o, trades, allow_bad=True)
            if face:
                return face[0]
        extra = [a for a in acts if a[0] == "extra_pp"]
        if extra:
            return extra[0]
        return END

    @staticmethod
    def _trade_ok(p, o, a):
        att, d = p.board[a[1]], o.board[a[2]]
        kills = att.atk >= d.hp or "bane" in att.kw
        survives = d.atk < att.hp or (att.super_evolved)
        return kills and (survives or follower_value(d) >= follower_value(att))

    @staticmethod
    def _best_trade(p, o, trades, allow_bad):
        def key(a):
            att, d = p.board[a[1]], o.board[a[2]]
            kills = att.atk >= d.hp or "bane" in att.kw
            return (kills, follower_value(d) - (0 if d.atk < att.hp else follower_value(att)))
        return max(trades, key=key)


# 評価関数の重み = プレイ方針
STYLES = {
    #            顔ダメ  自分体力  盤面   手札  EP温存  脅威警戒
    "aggro":    dict(face=2.0, life=0.3, board=0.8, hand=0.3, ep=0.2, threat=0.3),
    "balanced": dict(face=1.0, life=0.8, board=1.0, hand=0.6, ep=0.5, threat=0.8),
    "control":  dict(face=0.5, life=1.3, board=1.4, hand=0.9, ep=0.8, threat=1.3),
}


def evaluate(g, pid, w):
    if g.winner is not None:
        return 10000 if g.winner == pid else -10000
    me, op = g.players[pid], g.players[1 - pid]
    my_board = sum(follower_value(f) for f in me.board)
    op_board = sum(follower_value(f) for f in op.board)
    # 次の相手ターンに顔へ飛んでくる打点（守護で多少減る）
    op_atk = sum(f.atk for f in op.board)
    my_ward = sum(f.hp for f in me.board if "ward" in f.kw)
    incoming = max(0, op_atk - my_ward * 0.5)
    danger = max(0.0, incoming - me.hp + 6)  # 体力が打点に近いほど危険
    s = 0.0
    s += w["face"] * (LEADER_HP - op.hp)
    s += w["life"] * me.hp
    s += w["board"] * (my_board - op_board)
    s += w["hand"] * (len(me.hand) - len(op.hand))
    s += w["ep"] * (me.ep + me.sep * 1.5)
    s -= w["threat"] * danger * 2
    return s


class GreedyAgent(Agent):
    """各候補手を盤面コピー上で実行し、評価が一番高い手を選ぶ（ターン終了も候補の1つ）"""

    def __init__(self, style="balanced", weights=None):
        self.style = style
        self.w = weights or STYLES[style]
        self.name = f"greedy_{style}"

    def choose(self, g, acts):
        if len(acts) == 1:
            return acts[0]
        pid = g.current
        best, best_s = END, evaluate(g, pid, self.w)
        for a in acts:
            if a == END:
                continue
            h = g.copy()
            h.step(a)
            s = evaluate(h, pid, self.w)
            if s > best_s + 1e-9:
                best, best_s = a, s
        return best


def make_agent(name):
    if name == "random":
        return RandomAgent()
    if name.startswith("rule_"):
        return RuleAgent(name[5:])
    if name.startswith("greedy_"):
        return GreedyAgent(name[7:])
    raise ValueError(f"unknown agent: {name}")


ALL_AGENTS = ["random", "rule_aggro", "rule_control",
              "greedy_aggro", "greedy_balanced", "greedy_control"]

"""Shadowverse: Worlds Beyond 風ルールの対戦エンジン（画面なし・高速シミュレーション用）

再現しているルール
- リーダー体力20 / PP最大10 / 盤面5体 / 手札上限9（超過分は消滅）/ デッキ40枚
- 初期手札4枚＋マリガン、毎ターン1ドロー、デッキ切れで敗北
- 進化: EP2、先攻5ターン目・後攻4ターン目から。+2/+2と突進
- 超進化: SEP2、先攻7ターン目・後攻6ターン目から。+3/+3と突進。自分のターン中は
  ダメージを受けず能力で破壊されない。相手フォロワーを攻撃で倒すと相手リーダーに1ダメージ
  超進化時は【進化時】と【超進化時】の両方が発動
- 進化と超進化は合わせて1ターン1回
- エクストラPP: 後攻のみ。5ターン目までに1回、6ターン目以降に1回、そのターンだけPP+1
- キーワード: 守護 / 疾走 / 突進 / 必殺 / ドレイン
"""
from __future__ import annotations
import random

LEADER_HP = 20
MAX_PP = 10
BOARD_MAX = 5
HAND_MAX = 9
START_HAND = 4

# 対象を選ぶ効果の対象種別
CHOOSE_TARGETS = {"enemy_follower", "any_enemy", "own_follower"}


class CardDef:
    __slots__ = ("id", "name", "type", "cost", "atk", "hp", "keywords",
                 "fanfare", "evolve", "super_evolve", "spell", "last_word",
                 "choose")

    def __init__(self, d: dict):
        self.id = d["id"]
        self.name = d.get("name", d["id"])
        self.type = d.get("type", "follower")  # follower / spell
        self.cost = d["cost"]
        self.atk = d.get("atk", 0)
        self.hp = d.get("hp", 0)
        self.keywords = frozenset(d.get("keywords", []))
        self.fanfare = d.get("fanfare", [])
        self.evolve = d.get("evolve", [])
        self.super_evolve = d.get("super_evolve", [])
        self.spell = d.get("spell", [])
        self.last_word = d.get("last_word", [])
        main = self.spell if self.type == "spell" else self.fanfare
        self.choose = next((e["target"] for e in main if e.get("target") in CHOOSE_TARGETS), None)


class Follower:
    __slots__ = ("uid", "card", "atk", "hp", "max_hp", "kw", "evolved",
                 "super_evolved", "can_attack_face", "can_attack_follower", "attacked")

    def __init__(self, uid, card: CardDef):
        self.uid = uid
        self.card = card
        self.atk = card.atk
        self.hp = card.hp
        self.max_hp = card.hp
        self.kw = set(card.keywords)
        self.evolved = False
        self.super_evolved = False
        storm = "storm" in self.kw
        self.can_attack_face = storm
        self.can_attack_follower = storm or "rush" in self.kw
        self.attacked = False

    def copy(self):
        f = Follower.__new__(Follower)
        f.uid = self.uid; f.card = self.card; f.atk = self.atk; f.hp = self.hp
        f.max_hp = self.max_hp; f.kw = set(self.kw); f.evolved = self.evolved
        f.super_evolved = self.super_evolved; f.can_attack_face = self.can_attack_face
        f.can_attack_follower = self.can_attack_follower; f.attacked = self.attacked
        return f


class Player:
    __slots__ = ("idx", "hp", "deck", "hand", "board", "pp", "max_pp", "ep", "sep",
                 "turn", "evolved_this_turn", "is_second", "extra_early", "extra_late",
                 "extra_this_turn")

    def __init__(self, idx, deck, is_second):
        self.idx = idx
        self.hp = LEADER_HP
        self.deck = deck
        self.hand = []
        self.board = []
        self.pp = 0
        self.max_pp = 0
        self.ep = 2
        self.sep = 2
        self.turn = 0
        self.evolved_this_turn = False
        self.is_second = is_second
        self.extra_early = is_second
        self.extra_late = is_second
        self.extra_this_turn = False

    def copy(self):
        p = Player.__new__(Player)
        p.idx = self.idx; p.hp = self.hp; p.deck = list(self.deck); p.hand = list(self.hand)
        p.board = [f.copy() for f in self.board]; p.pp = self.pp; p.max_pp = self.max_pp
        p.ep = self.ep; p.sep = self.sep; p.turn = self.turn
        p.evolved_this_turn = self.evolved_this_turn; p.is_second = self.is_second
        p.extra_early = self.extra_early; p.extra_late = self.extra_late
        p.extra_this_turn = self.extra_this_turn
        return p

    # 進化・超進化の解禁ターン
    def can_evolve_now(self):
        return self.turn >= (4 if self.is_second else 5)

    def can_super_now(self):
        return self.turn >= (6 if self.is_second else 7)


# 行動: ("play", hand_idx, target) / ("evolve", board_idx, super?, target)
#       ("attack", board_idx, target)  target = -1 でリーダー
#       ("extra_pp",) / ("end",)
END = ("end",)


class Game:
    __slots__ = ("players", "current", "winner", "rng", "next_uid", "stats", "cards")

    def __init__(self, cards, deck_a, deck_b, rng: random.Random, first=0):
        self.cards = cards
        self.rng = rng
        da = [cards[c] for c in deck_a]; db = [cards[c] for c in deck_b]
        rng.shuffle(da); rng.shuffle(db)
        decks = [da, db]
        self.players = [Player(i, decks[i], is_second=(i != first)) for i in range(2)]
        self.current = first
        self.winner = None
        self.next_uid = 1
        self.stats = {"turns": 0, "face_damage": [0, 0], "evolves": [0, 0], "supers": [0, 0]}

    def copy(self):
        g = Game.__new__(Game)
        g.cards = self.cards
        g.players = [p.copy() for p in self.players]
        g.current = self.current; g.winner = self.winner
        g.rng = random.Random(self.rng.random())
        g.next_uid = self.next_uid
        g.stats = {"turns": 0, "face_damage": [0, 0], "evolves": [0, 0], "supers": [0, 0]}
        return g

    # ---------------- 基本処理 ----------------
    def me(self):
        return self.players[self.current]

    def opp(self):
        return self.players[1 - self.current]

    def draw(self, p: Player, n=1):
        for _ in range(n):
            if not p.deck:
                self.winner = 1 - p.idx  # ライブラリアウト
                return
            c = p.deck.pop()
            if len(p.hand) < HAND_MAX:
                p.hand.append(c)

    def deal_opening(self, mulligan_fns):
        for i, p in enumerate(self.players):
            self.draw(p, START_HAND)
            back = mulligan_fns[i](p.hand)
            if back:
                keep = [c for j, c in enumerate(p.hand) if j not in back]
                ret = [c for j, c in enumerate(p.hand) if j in back]
                p.hand = keep
                self.draw(p, len(ret))
                p.deck.extend(ret)
                self.rng.shuffle(p.deck)

    def start_turn(self):
        p = self.me()
        p.turn += 1
        self.stats["turns"] += 1
        p.max_pp = min(MAX_PP, p.max_pp + 1)
        p.pp = p.max_pp
        p.evolved_this_turn = False
        p.extra_this_turn = False
        for f in p.board:
            f.attacked = False
            f.can_attack_face = True
            f.can_attack_follower = True
        self.draw(p)

    def end_turn(self):
        self.current = 1 - self.current

    def summon(self, p: Player, card: CardDef):
        if len(p.board) >= BOARD_MAX:
            return None
        f = Follower(self.next_uid, card)
        self.next_uid += 1
        p.board.append(f)
        return f

    def protected(self, owner: Player, f: Follower):
        """超進化フォロワーは持ち主のターン中、ダメージと能力破壊を受けない"""
        return f.super_evolved and owner.idx == self.current

    def damage_follower(self, owner, f, n):
        if n <= 0 or self.protected(owner, f):
            return 0
        f.hp -= n
        return n

    def damage_leader(self, p, n, by=None):
        if n <= 0:
            return
        p.hp -= n
        if by is not None:
            self.stats["face_damage"][by] += n
        if p.hp <= 0 and self.winner is None:
            self.winner = 1 - p.idx

    def cleanup(self):
        """体力0以下のフォロワーを破壊し、ラストワードを処理"""
        changed = True
        while changed and self.winner is None:
            changed = False
            for p in (self.me(), self.opp()):
                dead = [f for f in p.board if f.hp <= 0]
                if dead:
                    changed = True
                    p.board = [f for f in p.board if f.hp > 0]
                    for f in dead:
                        self.resolve(p, f.card.last_word, None, None)

    # ---------------- 効果処理 ----------------
    def resolve(self, owner: Player, effects, target, source: Follower | None):
        enemy = self.players[1 - owner.idx]
        for e in effects:
            if self.winner is not None:
                return
            t, tg, n = e["type"], e.get("target"), e.get("amount", 0)
            if t == "damage":
                if tg == "enemy_follower" and target is not None and target < len(enemy.board):
                    self.damage_follower(enemy, enemy.board[target], n)
                elif tg == "any_enemy" and target is not None:
                    if target == -1:
                        self.damage_leader(enemy, n, owner.idx)
                    elif target < len(enemy.board):
                        self.damage_follower(enemy, enemy.board[target], n)
                elif tg == "enemy_leader":
                    self.damage_leader(enemy, n, owner.idx)
                elif tg == "all_enemy_followers":
                    for f in enemy.board:
                        self.damage_follower(enemy, f, n)
                elif tg == "all_followers":
                    for f in enemy.board:
                        self.damage_follower(enemy, f, n)
                    for f in owner.board:
                        if f is not source:
                            self.damage_follower(owner, f, n)
                elif tg == "random_enemy_follower" and enemy.board:
                    self.damage_follower(enemy, self.rng.choice(enemy.board), n)
            elif t == "destroy":
                if tg == "enemy_follower" and target is not None and target < len(enemy.board):
                    f = enemy.board[target]
                    if not self.protected(enemy, f):
                        f.hp = 0
            elif t == "heal":
                owner.hp = min(LEADER_HP, owner.hp + n)
            elif t == "draw":
                self.draw(owner, n)
            elif t == "buff":
                if tg == "self" and source is not None:
                    source.atk += e.get("atk", 0); source.hp += e.get("hp", 0)
                    source.max_hp += e.get("hp", 0)
                elif tg == "all_own_followers":
                    for f in owner.board:
                        f.atk += e.get("atk", 0); f.hp += e.get("hp", 0); f.max_hp += e.get("hp", 0)
                elif tg == "own_follower" and target is not None and target < len(owner.board):
                    f = owner.board[target]
                    f.atk += e.get("atk", 0); f.hp += e.get("hp", 0); f.max_hp += e.get("hp", 0)
            elif t == "summon":
                for _ in range(e.get("count", 1)):
                    self.summon(owner, self.cards[e["card"]])
            elif t == "keyword" and source is not None:
                source.kw.add(e["keyword"])
                if e["keyword"] == "storm":
                    source.can_attack_face = True; source.can_attack_follower = True
                if e["keyword"] == "rush":
                    source.can_attack_follower = True
        self.cleanup()

    # ---------------- 合法手 ----------------
    def target_options(self, choose, owner):
        enemy = self.players[1 - owner.idx]
        if choose == "enemy_follower":
            return list(range(len(enemy.board)))
        if choose == "any_enemy":
            return [-1] + list(range(len(enemy.board)))
        if choose == "own_follower":
            return list(range(len(owner.board)))
        return [None]

    def legal_actions(self):
        if self.winner is not None:
            return []
        p, o = self.me(), self.opp()
        acts = []
        seen = set()
        for i, c in enumerate(p.hand):
            if c.cost > p.pp or c.id in seen:
                continue
            seen.add(c.id)
            if c.type == "follower" and len(p.board) >= BOARD_MAX:
                continue
            opts = self.target_options(c.choose, p)
            if c.choose and not opts:
                if c.type == "spell":
                    continue  # 対象がいないスペルは使えない
                opts = [None]
            for t in opts:
                acts.append(("play", i, t))
        if not p.evolved_this_turn:
            can_evo = p.can_evolve_now() and p.ep > 0
            can_sup = p.can_super_now() and p.sep > 0
            for i, f in enumerate(p.board):
                if f.evolved:
                    continue
                if can_evo:
                    for t in self.evo_targets(f, False, p):
                        acts.append(("evolve", i, False, t))
                if can_sup:
                    for t in self.evo_targets(f, True, p):
                        acts.append(("evolve", i, True, t))
        wards = [j for j, f in enumerate(o.board) if "ward" in f.kw]
        for i, f in enumerate(p.board):
            if f.attacked or f.atk <= 0:
                continue
            if f.can_attack_follower:
                for j in (wards if wards else range(len(o.board))):
                    acts.append(("attack", i, j))
            if f.can_attack_face and not wards:
                acts.append(("attack", i, -1))
        if p.is_second and not p.extra_this_turn:
            if (p.turn <= 5 and p.extra_early) or (p.turn >= 6 and p.extra_late):
                if any(c.cost == p.pp + 1 for c in p.hand):  # 使って意味がある時だけ候補に
                    acts.append(("extra_pp",))
        acts.append(END)
        return acts

    def evo_targets(self, f, sup, owner):
        effs = (f.card.evolve + f.card.super_evolve) if sup else f.card.evolve
        ch = next((e["target"] for e in effs if e.get("target") in CHOOSE_TARGETS), None)
        if not ch:
            return [None]
        opts = self.target_options(ch, owner)
        return opts or [None]

    # ---------------- 行動の実行 ----------------
    def step(self, a):
        p, o = self.me(), self.opp()
        kind = a[0]
        if kind == "end":
            self.end_turn()
            return
        if kind == "extra_pp":
            p.pp += 1
            p.extra_this_turn = True
            if p.turn <= 5:
                p.extra_early = False
            else:
                p.extra_late = False
            return
        if kind == "play":
            _, i, t = a
            c = p.hand.pop(i)
            p.pp -= c.cost
            if c.type == "spell":
                self.resolve(p, c.spell, t, None)
            else:
                f = self.summon(p, c)
                if c.fanfare:
                    self.resolve(p, c.fanfare, t, f)
            return
        if kind == "evolve":
            _, i, sup, t = a
            f = p.board[i]
            p.evolved_this_turn = True
            f.evolved = True
            f.can_attack_follower = True
            f.kw.add("rush")
            if sup:
                p.sep -= 1
                f.super_evolved = True
                f.atk += 3; f.hp += 3; f.max_hp += 3
                self.stats["supers"][p.idx] += 1
                self.resolve(p, f.card.evolve + f.card.super_evolve, t, f)
            else:
                p.ep -= 1
                f.atk += 2; f.hp += 2; f.max_hp += 2
                self.stats["evolves"][p.idx] += 1
                self.resolve(p, f.card.evolve, t, f)
            return
        if kind == "attack":
            _, i, j = a
            att = p.board[i]
            att.attacked = True
            if j == -1:
                self.damage_leader(o, att.atk, p.idx)
                if "drain" in att.kw:
                    p.hp = min(LEADER_HP, p.hp + att.atk)
                return
            d = o.board[j]
            dealt = self.damage_follower(o, d, att.atk)
            self.damage_follower(p, att, d.atk)
            if "bane" in att.kw and dealt > 0 and not self.protected(o, d):
                d.hp = 0
            if "bane" in d.kw and d.atk > 0 and not self.protected(p, att):
                att.hp = 0
            if "drain" in att.kw and dealt > 0:
                p.hp = min(LEADER_HP, p.hp + dealt)
            killed = d.hp <= 0
            self.cleanup()
            if killed and att.super_evolved and self.winner is None:
                self.damage_leader(o, 1, p.idx)
            return
        raise ValueError(a)


def play_game(cards, deck_a, deck_b, agent_a, agent_b, seed, first=0, max_turns=60):
    """1試合を実行して結果を返す。agent_a はデッキA側（players[0]）"""
    rng = random.Random(seed)
    g = Game(cards, deck_a, deck_b, rng, first=first)
    agents = [agent_a, agent_b]
    g.deal_opening([agent_a.mulligan, agent_b.mulligan])
    while g.winner is None and g.stats["turns"] < max_turns:
        g.start_turn()
        if g.winner is not None:
            break
        agents[g.current].take_turn(g)
    return {
        "winner": g.winner,  # 0=A, 1=B, None=引き分け（ターン上限）
        "first": first,
        "turns": g.stats["turns"],
        "hp": [g.players[0].hp, g.players[1].hp],
        "evolves": g.stats["evolves"],
        "supers": g.stats["supers"],
    }

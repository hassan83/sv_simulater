"""ルール確認テスト:  python -m pytest -q  または  python test_rules.py"""
import random
from engine import CardDef, Game, END

CARDS = {d["id"]: CardDef(d) for d in [
    {"id": "v", "cost": 1, "atk": 2, "hp": 2},
    {"id": "big", "cost": 1, "atk": 5, "hp": 5},
    {"id": "ward", "cost": 1, "atk": 1, "hp": 3, "keywords": ["ward"]},
    {"id": "storm", "cost": 1, "atk": 3, "hp": 1, "keywords": ["storm"]},
    {"id": "bane", "cost": 1, "atk": 1, "hp": 1, "keywords": ["bane"]},
    {"id": "c3", "cost": 3, "atk": 3, "hp": 3},
]}


def new_game():
    g = Game(CARDS, ["v"] * 40, ["v"] * 40, random.Random(0), first=0)
    g.deal_opening([lambda h: set(), lambda h: set()])
    return g


def put(g, pid, cid):
    f = g.summon(g.players[pid], CARDS[cid])
    f.can_attack_face = f.can_attack_follower = True
    return f


def test_ward_blocks_face():
    g = new_game(); g.start_turn()
    put(g, 0, "v"); put(g, 1, "ward")
    acts = g.legal_actions()
    assert ("attack", 0, -1) not in acts and ("attack", 0, 0) in acts


def test_storm_and_summoning_sickness():
    g = new_game(); g.start_turn()
    g.summon(g.me(), CARDS["storm"]); g.summon(g.me(), CARDS["v"])
    acts = g.legal_actions()
    assert ("attack", 0, -1) in acts       # 疾走は即リーダーへ
    assert not any(a[0] == "attack" and a[1] == 1 for a in acts)  # 通常は召喚酔い


def test_evolve_timing():
    g = new_game()
    p0, p1 = g.players
    p0.turn = 4; assert not p0.can_evolve_now()
    p0.turn = 5; assert p0.can_evolve_now() and not p0.can_super_now()
    p0.turn = 7; assert p0.can_super_now()
    p1.turn = 4; assert p1.can_evolve_now()
    p1.turn = 6; assert p1.can_super_now()


def test_super_evolve_immune_and_bonus_damage():
    g = new_game()
    g.players[0].turn = 6; g.start_turn()  # 先攻7ターン目
    f = put(g, 0, "v")
    put(g, 1, "big")
    g.step(("evolve", 0, True, None))
    assert f.atk == 5 and f.hp == 5 and g.players[0].sep == 1
    hp_before = g.players[1].hp
    g.step(("attack", 0, 0))
    assert f.hp == 5                        # 自ターン中はダメージを受けない
    assert not g.players[1].board           # 相手は倒れる
    assert g.players[1].hp == hp_before - 1  # 撃破ボーナスで1ダメージ


def test_super_evolve_vs_bane_on_own_turn():
    g = new_game()
    g.players[0].turn = 6; g.start_turn()
    f = put(g, 0, "v"); put(g, 1, "bane")
    g.step(("evolve", 0, True, None))
    g.step(("attack", 0, 0))
    assert g.players[0].board and f.hp > 0  # 必殺でも破壊されない


def test_one_evolve_per_turn():
    g = new_game()
    g.players[0].turn = 6; g.start_turn()
    put(g, 0, "v"); put(g, 0, "v")
    g.step(("evolve", 0, False, None))
    assert not any(a[0] == "evolve" for a in g.legal_actions())


def test_extra_pp_second_player_only():
    g = new_game()
    g.start_turn()
    assert ("extra_pp",) not in g.legal_actions()  # 先攻は使えない
    g.step(END); g.start_turn()
    g.me().hand.append(CARDS["c3"]); g.me().max_pp = 2; g.me().pp = 2
    assert ("extra_pp",) in g.legal_actions()
    g.step(("extra_pp",))
    assert g.me().pp == 3 and not g.me().extra_early
    g.me().turn = 6
    g.me().extra_this_turn = False
    g.me().pp = 2
    assert ("extra_pp",) in g.legal_actions()  # 6ターン目以降にもう1回


def test_deck_out_loses():
    g = new_game()
    g.players[0].deck = []
    g.start_turn()
    assert g.winner == 1


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); n += 1
    print(f"{n} tests passed")

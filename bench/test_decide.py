"""python3 -m unittest bench.test_decide (from the repository root). Small invented games, no game data."""
import json, pathlib, sys, unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent / "score"))
import decide

PRICE = {'FooKnightHorde': 800, 'FooOrcHorde': 100, 'FooPikeHorde': 300, 'FooPikeBowComboHorde': 600, 'FooHero': 2000, 'FooFarm': 200}
HOME, HIS = (0, 0), (4000, 0)
NAMES = {'rider': ('FooKnightHorde', 256 | 2), 'orc': ('FooOrcHorde', 256 | 1), 'pike': ('FooPikeHorde', 256 | 1), 'combo': ('FooPikeBowComboHorde', 256 | 1), 'hero': ('FooHero', 4),
         'farm': ('FooFarm', 64), 'well': ('FooWell', 64), 'house': ('FooBarracks', 64)}


def unit(i, what, at, player=4, men=10, health=1.0, target=0):
    name, kind = NAMES[what]
    return dict(id=i, player=player, kind=kind, name=name, at=at, men=men, full=10, health=health, target=target, fighting=int(target > 0))


def play(rows, minutes=6, **more):
    """rows: function(shot number) -> units; one shot every 20 seconds"""
    shots = {n * 100 + 1: rows(n) for n in range(minutes * 3)}
    a = dict(gold=[(f, 500) for f in shots], me=4, foes=[5], homes=(HOME, HIS), price=PRICE, houses_felled=6, minutes=minutes)
    a.update(more)
    return decide.measure(shots, **a)


class Measures(unittest.TestCase):
    def test_every_decision_is_answered_with_a_number_or_nothing(self):
        m = play(lambda n: [unit(1, 'rider', (100, 0))])
        self.assertEqual(set(m), set(decide.DECISIONS))
        self.assertTrue(all(v is None or isinstance(v, (int, float)) for v in m.values()))

    def test_where_the_army_stands(self):
        m = play(lambda n: [unit(1, 'rider', (3000 if n >= 6 else 100, 0)), unit(2, 'rider', (0, 100))])
        self.assertAlmostEqual(m['there_first'], 601 / 300)
        self.assertAlmostEqual(m['army_his'], 0.5)
        self.assertAlmostEqual(m['army_home'], 0.5)
        self.assertEqual(m['big_first'], decide.NEVER)      # one battalion is a raid, not a big visit
        self.assertEqual(m['houses_felled'], 5)

    def test_big_visit_needs_three_and_two_fifths_of_the_army(self):
        far = lambda n: 3000 if 6 <= n < 9 else 100
        m = play(lambda n: [unit(i, 'rider', (far(n), i * 10)) for i in range(1, 4)])
        self.assertAlmostEqual(m['big_first'], 601 / 300)
        self.assertAlmostEqual(m['big_long'], 1.0)
        many_at_home = play(lambda n: [unit(i, 'orc', (far(n), i * 10)) for i in range(1, 4)] + [unit(9, 'hero', (0, 0))])
        self.assertEqual(many_at_home['big_first'], decide.NEVER)

    def fights(self, survives):
        """three fights of one rider battalion each against twice its value"""
        def rows(n):
            out = []
            for k in range(3):
                start = 3 + 4 * k
                if n < start or survives or n == start:
                    at = (2000, k * 1500) if n == start else (100, k * 1500)
                    out.append(unit(10 + k, 'rider', at, target=50 + k if n == start else 0))
                out.append(unit(50 + k, 'rider', (2100, k * 1500), player=5))
                out.append(unit(60 + k, 'rider', (2100, k * 1500 + 50), player=5))
            return out
        return play(rows)

    def test_leaving_a_fight_is_not_dying_in_it(self):
        self.assertEqual(self.fights(True)['riders_die'], 0)
        self.assertEqual(self.fights(False)['riders_die'], 1)
        self.assertEqual(self.fights(True)['odds'], 0.5)

    def test_cheap_battalions_do_not_count_as_dear(self):
        rows = lambda n: [unit(i, 'orc', (2000, i), target=99) for i in range(1, 5) if n < 5] + [unit(99, 'hero', (2050, 0), player=5)]
        self.assertIsNone(play(rows)['dear_die'])

    def test_combining_is_not_dying(self):
        rows = lambda n: ([unit(1, 'pike', (100, 0)), unit(2, 'pike', (120, 0))] if n < 15 else [unit(3, 'combo', (110, 0))])
        self.assertEqual(decide.merged({n: rows(n) for n in range(18)}, range(18)), {1, 2})

    def test_a_farm_taken_again_soon(self):
        farm = lambda i, y: unit(i, 'farm', (1500, y))
        rows = lambda n: [unit(1, 'rider', (0, 0))] + ([farm(10, 0)] if n < 5 else [farm(11, 0)] if n > 7 else []) + ([farm(20, 900)] if n < 5 else [])
        self.assertAlmostEqual(play(rows, minutes=8)['retaken'], 0.5)

    def test_the_well(self):
        well = unit(9, 'well', (0, 0))
        rows = lambda n: [well, unit(1, 'rider', (0, 50) if 4 <= n < 8 else (1500, 0), health=0.4 if 2 <= n < 6 else 1.0)]
        self.assertAlmostEqual(play(rows)['healed'], 5 / 6)

    def test_value_that_lives_and_heroes(self):
        rows = lambda n: [unit(1, 'hero', (0, 0)), *([unit(2, 'rider', (0, 10))] if n < 20 else [])]
        m = play(rows, minutes=11)
        self.assertAlmostEqual(m['alive_10'], 2000 / 2800)
        self.assertEqual((m['heroes_10'], m['units_10'], m['alive_15']), (1, 1, None))


class Report(unittest.TestCase):
    PROS = {'Foo': {'there_share': dict(all=[0.4, 0.5, 0.6, 20], won=[0.6, 0.7, 0.8, 10], lost=[0.3, 0.4, 0.5, 10], side='more', pays=True)}}

    def star(self, value):
        text = []
        result = decide.report([('new', {'Foo': [dict.fromkeys(decide.DECISIONS, value)] * 3}, {'Foo': {'W': 1}})], self.PROS, text.append)
        self.assertIn('not a score', ''.join(text))
        self.assertIn('won 1', ''.join(text))
        return result['new']['Foo']['there_share']['outside']

    def test_only_the_losing_side_is_a_fault(self):
        self.assertTrue(self.star(0.3))
        self.assertFalse(self.star(0.5))
        self.assertFalse(self.star(0.9))                    # further out, but on the side of those who win

    def test_the_file_of_the_players_holds_only_quartiles(self):
        pros = json.loads((pathlib.Path(decide.__file__).parent / 'pros.json').read_text())
        self.assertEqual(sorted(pros), ['Gondor', 'Isengard', 'Mordor', 'Rohan'])
        for faction in pros.values():
            for key, v in faction.items():
                self.assertIn(key, decide.DECISIONS)
                self.assertEqual(set(v), {'all', 'won', 'lost', 'side', 'pays'})
                self.assertEqual(len(v['all']), 4)


if __name__ == '__main__':
    unittest.main()

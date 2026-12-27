"""The scorecard's own opponents, made from EA's scripts. ea-0, ea-33, ea-67, ea-100: EA's Hard AI with that percentage of every
bonus. rush, boom, turtle: the same AI at STYLE_LEVEL with another plan. Nothing here is part of the AI that players get."""
import build, core

LEVELS = {'ea-0': 0, 'ea-33': 1 / 3, 'ea-67': 2 / 3, 'ea-100': 1, 'ea-check': 1}      # ea-100 is EA's scripts untouched; ea-check has the levels' machinery at 100%
STYLE_LEVEL = 1 / 3
FIRST = {'Rohan': 4, 'Gondor': 3, 'Isengard': 1, 'Mordor': 1}      # EA's own opening with a soldiers' building at once
# seconds to the first attack and between attacks; farms allowed at tech 1, 2, 3; money EA wants in hand before it orders a team
STYLES = {'rush': dict(first=60, again=45, farms=(2, 2, 3), bank=100, opening=FIRST),
          'boom': dict(first=540, again=90, farms=(7, 8, 100), bank=700, stay_home=True),
          'turtle': dict(first=1e6, again=1e6, farms=(4, 5, 100), bank=350, tower_threat=0, stay_home=True)}
ROAMING = {'b_Attack - Hunt Immediate', 'b_AIAttack - Patrol Combat Areas', 'TS Patrol Team'}      # what EA's teams do before the first attack
AT_HOME = 'b_Defend Patrol Base Defense Nodes'

NAMES = {*LEVELS, *STYLES}


def grade(c, level):
    """Leaves `level` (0 to 1) of EA's bonuses. features/fair.py knows where they all are; a second copy of it under other names
    works beside the one of the tested AI."""
    fair = build.feature('fair')
    fair.OURS, fair.UNDO = 'Upgrade_ScoreGrade', 'ScoreGrade_Undo'
    price, walls = fair.cost, fair.walls
    fair.cost = lambda upgrade: round(price(upgrade) * (1 - level))
    fair.walls = lambda c: walls(c, spare=round(1000 * (1 - level)))
    fair.apply(c, damage=100 + 50 * level, armour=50 * level, production=100 + 50 * level, gifts=100 * level)
    path = 'data/ini/default/object.ini'
    c.files[path] = c.files[path].replace('ModuleTag_ProAIFair', 'ModuleTag_ScoreGrade')


def style(c, first, again, farms, bank, opening=None, tower_threat=None, stay_home=False):
    values = {'g_PREDBUILD_MAX_ECON': farms[0], 'g_PREDBUILD_MAX_ECON_TECHLVL1': farms[0], 'g_PREDBUILD_MAX_ECON_TECHLVL2': farms[1],
              'g_PREDBUILD_MAX_ECON_TECHLVL3': farms[2], 'g_ECON_MONEY_REQD_TO_BUILD_TEAM': bank, 'g_ECON_MONEY_REQD_TO_BUILD_TEAM_TECH_LVL1': bank}
    if tower_threat is not None:
        values['g_DEFENSE_TURRET_THREAT_TO_BUILD'] = tower_threat
    timer = lambda seconds: ('SET_MILLISECOND_TIMER', 'nx_Again', float(seconds))
    for faction, m in c.SK.items():
        def change(name, p):
            if name == 'SET_COUNTER' and p[0] in values:
                return name, p[0], values[p[0]]
            if name == 'SET_RANDOM_COUNTER' and p[0] == 'g_Skirmish_Random_AI_Type' and opening:
                return 'SET_COUNTER', p[0], opening[faction]
        hard = {s.label() for s in m.scripts() if s.label().startswith('g_Init - ') and not s.label().endswith(('Medium', 'Easy'))}
        if core.edit_actions(m, change, only=hard) < 6:
            raise ValueError(f'{faction}: EA\'s start values have moved')
        go = core.ON + [('FLAG', 'AI_Attack_On', 1), ('TIMER_EXPIRED', 'nx_Again')]
        m.add(m.make('Score - First attack', core.ALWAYS, [timer(first)], oneshot=True, hard_only=True))
        for name in ('a_Launch - Launch Attack - Hard', 'a_Launch - Launch Attack - Hard Tech 2'):
            m.replace(name, m.make(name, [go], [('CALL_SUBROUTINE', 'Launch Attack ')], every=5, hard_only=True, active=name.endswith('Hard')))
        if stay_home:
            own = c.faction(faction)
            teams = own.teams()
            for team in teams:
                if team.get('teamOnCreateScript', (3, ''))[1] in ROAMING and not team['teamName'][1].startswith('Hero'):
                    team['teamOnCreateScript'] = (3, AT_HOME)
            own.set_teams(teams)
    # every attack goes through this one script, whoever asks for it
    attack = c.lib('ai_attack_execution')
    launch = core.need(attack, 'Launch Attack ')
    condition = core.e.C('OrCondition', 1, b'', core.leafs(attack, 'Condition', [('TIMER_EXPIRED', 'nx_Again')]))
    launch.kids = [condition] + [k for k in launch.kids if k.name != 'OrCondition'] + core.leafs(attack, 'ScriptAction', [timer(again)])


def assemble(name):
    c = core.Ctx([name])
    c.files, c.human = {}, False
    if name in STYLES:
        style(c, **STYLES[name])
        grade(c, STYLE_LEVEL)
    elif name != 'ea-100':
        grade(c, LEVELS[name])
    return c

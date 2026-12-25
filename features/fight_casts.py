from core import *
from build import feature
DOC='War Chant, Eye of Sauron, Darkness and Taint are cast seconds after contact, one after the other, on the own battalion with the most enemies around it; the Eye then follows the fight; a power that finds no fight for a while is cast by EA\'s own rule'
ORDER=171                                 # after everything that adds teams
NEEDS=('raids','combos','mordor')
TEAMS=[f'AI Attack Weakpoint - {k}' for k in('Infantry','Archers','Cavalry')]+['AI Attack Hunt Team','NX Combined']
# power: (seconds of contact before it is cast, seconds it may stand ready without a fight before EA's rule casts it, that rule)
CASTS={'Isengard':{'WarChant':(2,40,'b_Spell - War Chant - Attacking')},
       'Mordor':{'EyeofSauron':(3,20,'b_Spell - Eye of Sauron - When Ready'),'Darkness':(5,20,'b_Spell - Darkness - When Ready'),'Taint':(7,30,'b_Spell - Taint - When Attacking')}}
SPOT,GOAL,EYE='NX Fight Spot','NXFightGoal','NX Fight Eye';NEAR='SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER'
def ready(p):return ('SKIRMISH_SPECIAL_POWER_READY',ME,'SpellBook'+p)
def apply(c,levels='6+14+24',near=130.0):
    feature('raids').marker(c,SPOT);feature('raids').marker(c,GOAL,GOAL);S=c.lib('ai_spell_execution');levels=[int(x) for x in str(levels).split('+')]
    for f,casts in CASTS.items():
        m=c.faction(f);teams=TEAMS+(['NX Troll Band'] if f=='Mordor' else []);have={d['teamName'][1] for d in m.teams()}
        if not have.issuperset(teams):raise ValueError((f,set(teams)-have))
        N=lambda x:f'NX Fight {x} {f}';call=lambda x:('CALL_SUBROUTINE',N(x))
        sub=lambda x,when,do,els=():m.add(m.make(N(x),when,do,els=els,sub=True))
        here=ON+[('SKIRMISH_PLAYER_FACTION',ME,f),('FLAG','AI_Spells_On',1)];eye=('PLAYER_HAS_OBJECT_COMPARISON',ME,GE,1,'EyeOfSauron')
        m.add(m.make(N('Start'),ALWAYS,[('SET_COUNTER','nx_FightSecs',0)]+[('SET_COUNTER',f'nx_Wait{p}',0) for p in casts],oneshot=True),
              m.make(N('Watch'),[here+[ready(p)] for p in casts]+[here+[eye]]*(f=='Mordor'),[('SET_COUNTER','nx_FightBest',0)]+[call(f'Look {k}') for k in range(len(teams))]+[call('Seconds')]+[call(f'At {k} {i}') for k in range(len(teams)) for i in(0,1)]+[call(f'Wait {p}') for p in casts],every=1))
        for k,t in enumerate(teams):
            # Not the middle of the team, where before this feature a War Chant had no enemy within reach in most casts: the enemy
            # nearest the team, and the own battalion nearest him. The nearest-object action only looks at one player of a group.
            ref=f'NX_FIGHT_{k}';look=[]
            for i,who in enumerate((EN,"<This Player's Enemy>")):
                r=f'{ref}_{i}';home=(NEAR,'BaseDefenseNode5',ME,t)
                look+=[(*home,'NX_FOE'),(*home,r),(NEAR,'NX Raid Army',who,t,'NX_FOE'),('TEAM_DELETE',SPOT),('CREATE_REINFORCEMENT_TEAM_AT_UNIT_POSITION',SPOT,'NX_FOE'),(NEAR,'NX Raid Army',ME,SPOT,r)]+[call(f'Level {k} {i} {x}') for x in levels]
                for x in levels:sub(f'Level {k} {i} {x}',[[('COUNTER','nx_FightBest',LT,x),('UNIT_THREAT_LEVEL',r,GE,float(x),float(near))]],[('SET_COUNTER','nx_FightBest',x),('SET_COUNTER','nx_FightTeam',10*k+i)])
                sub(f'At {k} {i}',[[('COUNTER','nx_FightTeam',EQ,10*k+i),('COUNTER','nx_FightSecs',GE,1)]],[('TEAM_DELETE',SPOT),('CREATE_REINFORCEMENT_TEAM_AT_UNIT_POSITION',SPOT,r),('SET_FLAG','nx_FightCast',0)]+[call(f'Cast {p}') for p in casts]+[('TEAM_DELETE',GOAL),('CREATE_REINFORCEMENT_TEAM_AT_UNIT_POSITION',GOAL,r),call('Eye')]*(f=='Mordor'))
            sub(f'Look {k}',[[('TEAM_SOME_HAVE_OBJECT_STATUS',t,'IS_ATTACKING')]],look)
        sub('Seconds',[[('COUNTER','nx_FightBest',GE,1)]],[('COUNTER_MATH_VALUE','nx_FightSecs',ADD,1)],els=[('SET_COUNTER','nx_FightSecs',0)])
        if f=='Mordor':                        # it flies at 200 and lives 50 s; EA sends it from the enemy's keep to his archers and back
            sub('Eye',[[eye]],[('TEAM_RECRUIT_UNITS_FROM_TEAM',EYE,1,'EyeOfSauron','AI Spell - Eye Of Sauron'),('TEAM_RECRUIT_UNITS',EYE,1,'EyeOfSauron'),
                               ('TEAM_MOVE_TO_NEAREST_OBJECT_OF_TYPE_OWNED_BY_PLAYER',EYE,GOAL,ME),('INCREMENT_COUNTER',1,'nx_EyeMoves')])
        for p,(secs,patience,stock) in casts.items():
            fire=('TEAM_USE_COMMANDBUTTON_ABILITY','AI Spellbook','Command_SpellBookDarkness') if p=='Darkness' else ('FIRE_SPECIAL_POWER_ON_TEAM',ME,'SpellBook'+p,SPOT)
            sub(f'Cast {p}',[[('FLAG','nx_FightCast',0),('COUNTER','nx_FightSecs',GE,secs),ready(p)]],[('SET_FLAG','nx_FightCast',1),fire,('SET_COUNTER',f'nx_Wait{p}',0),('INCREMENT_COUNTER',1,f'nx_Fight{p}')])       # one a second
            sub(f'Wait {p}',[[ready(p)]],[('COUNTER_MATH_VALUE',f'nx_Wait{p}',ADD,1)])
            s=need(S,stock)
            for g in groups(s):g.kids.append(S._leaf('Condition',('COUNTER',f'nx_Wait{p}',GE,patience)))
            s.kids+=leafs(S,'ScriptAction',[('SET_COUNTER',f'nx_Wait{p}',0),('INCREMENT_COUNTER',1,f'nx_Late{p}')])
    X=c.M['ai_initialize'];ts=X.teams();X.set_teams(ts+[{**next(d for d in ts if d['teamName'][1]=='AI Sequencer'),'teamName':(3,EYE)}])
    # EA's second rule for the Eye waits until every soldier of the team attacks, and then does what the new rule does
    n=0;m=c.faction('Mordor');ts=m.teams()
    for d in ts:
        for k in [k for k,v in d.items() if k.startswith('teamGenericScriptHook') and v[1]=='b_Spell - Eye of Sauron - When Attacking']:d[k]=(3,'');n+=1
    if not n:raise ValueError('Eye of Sauron hook')
    m.set_teams(ts)

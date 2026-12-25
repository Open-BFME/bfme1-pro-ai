from core import *
from build import feature
DOC='one or two battalions (cavalry once there is a stable) stand at an outlying plot and answer raids on own and allied plots and outposts; they leave a fight they would lose to the army, and join it after `idle` quiet seconds until the next raid'
ORDER=156
NEEDS=('defend',)                         # it looks at every place (`NXDef Look`) and calls the scripts `NXDef Raid ...` made here
GUARD='NXDef Guard'
# (unit, battalions, bill, factory): riders once their factory stands, soldiers before that
RIDERS={'Gondor':('GondorKnightHorde',1,800,'GondorStable'),'Rohan':('RohanRohirrimHorde',1,650,'RohanStable'),'Isengard':('IsengardWargRiderHorde',1,700,'IsengardWargPit')}
FOOT={'Gondor':('GondorFighterHorde',2,300),'Rohan':('RohanPeasantHorde',2,300),'Isengard':('IsengardFighterHorde',1,400),'Mordor':('MordorFighterHorde',2,0)}
def raids(c,few,many,reach,idle):
    D=c.lib('ai_defend_execution');T_='nx_DefThreat';sub=lambda n,when,do,els=():D.make(f'NXDef Raid {n}',when,do,els=els,sub=True);F=feature('defend');P=F.PLACES
    D.add(D.make('NXDef Raid Init',ALWAYS,[('SET_COUNTER',f'nx_Def{x}',0) for x in('Raid','Raids','Guards','Fled')]+[('SET_COUNTER','nx_DefWatch',1),('SET_MILLISECOND_TIMER','nx_DefIdle',float(idle)+180)],oneshot=True,hard_only=True),
          sub('Reset',ALWAYS,[('SET_COUNTER',f'nx_Def{x}',0) for x in('RaidNew','RaidBest','HasGuard')]+[('CALL_SUBROUTINE','NXDef Raid Guard')]),
          sub('Guard',[[('TEAM_HAS_UNITS',GUARD)]],[('SET_COUNTER','nx_DefHasGuard',1)]),
          sub('Rank',[[('COUNTER',T_,GE,few)]],[('SET_COUNTER','nx_DefWatch',1),('SET_MILLISECOND_TIMER','nx_DefIdle',float(idle))]+[('CALL_SUBROUTINE',f'NXDef Raid Near {k}') for k in P]),
          # an army stands in a player's base anyway
          *[sub(f'Near {k}',[[('COUNTER','nx_DefPlace',EQ,k),('COUNTER',T_,LT,many),('COUNTER_COUNTER',T_,GT,'nx_DefRaidBest'),('DISTANCE_BETWEEN_OBJ','NX_DEF_HOME',f,LT,float(reach)),*[('COUNTER',f'nx_DefFriend{k}',EQ,0)]*(k in F.STARTS)]],
              [('SET_COUNTER_TO_COUNTER','nx_DefRaidBest',T_),('SET_COUNTER','nx_DefRaidNew',k)]) for k,f in P.items()],
          sub('Decide',ALWAYS,[('CALL_SUBROUTINE','NXDef Raid New'),('SET_COUNTER_TO_COUNTER','nx_DefRaid','nx_DefRaidNew')]),
          sub('New',[[('COUNTER','nx_DefRaidNew',GE,1),('COUNTER_COUNTER','nx_DefRaid',NE,'nx_DefRaidNew')]],[('INCREMENT_COUNTER',1,'nx_DefRaids')]),
          D.make('NXDef Raid Idle',[[('TIMER_EXPIRED','nx_DefIdle')]],[('SET_COUNTER','nx_DefWatch',0)],every=5,hard_only=True))
def orders(c,many):
    D=c.lib('ai_defend_execution');F=feature('defend');add=lambda n,when,do,every=0:D.add(D.make(f'NXDef Guard {n}',when,do,sub=True,every=every))
    well=('TEAM_STATE_IS_NOT',T,'AI_RETREATING');foes=lambda cmp,n,r:('TEAM_THREAT_LEVEL',T,cmp,float(n),float(r));raid=('COUNTER','nx_DefRaid',GE,1);out=lambda v:('TEAM_SET_CUSTOM_STATE',T,'NX_DEF_OUT',v)
    F.walk(c,'Guard Walk','nx_DefRaid',('TEAM_GUARD',T))
    add('Muster',ALWAYS,[('TEAM_MERGE_INTO_TEAM',T,GUARD),('TEAM_SET_STATE',GUARD,'AI_DEFENDING'),('TEAM_SET_ATTITUDE',GUARD,2),('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',GUARD,'NXDef Guard Post'),('INCREMENT_COUNTER',1,'nx_DefGuards')])
    add('Post',ALWAYS,[(F.MOVE,T,'Economy_Flags',ME),('TEAM_GUARD',T)])               # the own plot nearest to where they are, so also the one last raided
    add('March',[[raid,well,foes(LT,3,400)]],[*F.run('Guard Walk'),out(1)],6)
    add('Fight',[[raid,well,foes(GE,3,400)]],[('TEAM_HUNT',T),out(1)],8)
    add('Done',[[('COUNTER','nx_DefRaid',EQ,0),well,('TEAM_HAS_CUSTOM_STATE',T,'NX_DEF_OUT')]],[out(0),('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',T,'NXDef Guard Post')],3)
    add('Flee',[[well,foes(GE,many,400)]],[('TEAM_SET_STATE',T,'AI_RETREATING'),('TEAM_SET_ATTITUDE',T,-3),out(0),('INCREMENT_COUNTER',1,'nx_DefFled'),('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',T,'NXDef Guard Back')],1)
    add('Back',ALWAYS,[(F.MOVE,T,'BaseDefenseNode5',ME),('TEAM_SET_ATTITUDE',T,2),('TEAM_GUARD_FOR_SECONDS',T,10),('TEAM_SET_STATE',T,'AI_DEFENDING'),out(1)])
    add('Join',[[('FLAG','lf_Launch_Attack',1),('COUNTER','nx_DefWatch',EQ,0),well]],[('TEAM_MERGE_INTO_TEAM',T,F.WAITING)])
    return [f'NXDef Guard {x}' for x in('March','Fight','Done','Flee','Join')]
def apply(c,few=4,many=24,reach=2800,idle=240,army=3,prio=99):
    raids(c,few,many,reach,idle);hooks=orders(c,many);A=c.lib('ai_attack_execution');own=lambda cmp,n,what:('PLAYER_HAS_OBJECT_COMPARISON',ME,cmp,n,what)
    for f in FAC:
        m=c.faction(f);ts=m.teams();like=next(d for d in ts if 'b_Econ_Secure_LumberMill' in d.get('teamOnCreateScript',(3,''))[1])
        like={k:v for k,v in like.items() if not k.startswith(('teamUnit','teamGenericScriptHook','teamProductionCondition'))};like.update(teamMaxInstances=(1,1),teamIsAIRecruitable=(0,0),teamInitialIdleSeconds=(1,0))
        want=[('FLAG','AI_Attack_On',1),('COUNTER','nx_DefWatch',EQ,1),('COUNTER','nx_DefHasGuard',EQ,0),own(GE,1,'Economy_Flags'),own(GE,army,'Offensive_Units'),('COUNTER_COUNTER','g_Economy_Current_Money',GE,'g_ECON_MONEY_REQD_TO_BUILD_TEAM')]
        kinds=[('Riders',*RIDERS[f][:3],own(GE,1,RIDERS[f][3]))] if f in RIDERS else []
        kinds.append(('Foot',*FOOT[f],own(EQ,0,RIDERS[f][3]) if f in RIDERS else ('CONDITION_TRUE',)))
        for kind,unit,size,bill,when in kinds:
            cond=f'NXDef BC {f} {kind}';A.add(A.make(cond,[ON+want+[when,('COUNTER','g_Economy_Current_Money',GE,bill)]],[('NO_OP',)],sub=True))
            ts.append({**like,'teamName':(3,f'{GUARD} {kind}'),'teamUnitType1':(3,unit),'teamUnitMinCount1':(1,size),'teamUnitMaxCount1':(1,size),
                       'teamProductionPriority':(1,prio),'teamProductionCondition':(3,cond),'teamOnCreateScript':(3,f'{GUARD} Muster')})
        d={**like,'teamName':(3,GUARD),'teamOnCreateScript':(3,''),'teamProductionPriority':(1,0)}
        e.set_hooks(d,hooks+[f'NX - Buy {f}']*c.has('upgrades'));m.set_teams(ts+[d])

from core import *
DOC='small teams raid the enemy\'s economy plots all game beside the main army, each on a plot of its own; free economy plots are claimed by whoever stands there'
ORDER=149                                 # after isengard, whose warg teams get the routes made here
NEEDS=('mass','spend')
# name: (unit, battalions, bill, flee, far). flee: with this many enemy soldiers within 200 the team leaves (a rider counts as two).
# far: the team picks a plot anywhere on the map, not the nearest one, so that two teams go to two places.
TEAMS={'Gondor':{'Foot':('GondorFighterHorde',2,300,14,0),'Riders':('GondorKnightHorde',1,800,20,1)},
       'Rohan':{'Foot':('RohanPeasantHorde',2,300,14,0),'Riders':('RohanRohirrimHorde',1,600,20,1)},
       'Isengard':{'Foot':('IsengardFighterHorde',1,400,20,0)},                        # its riders are the warg teams of `isengard`
       'Mordor':{'Foot':('MordorFighterHorde',2,0,24,0),'Foot 2':('MordorFighterHorde',2,0,24,1)}}
FRESH='NX_RAID_FRESH';WARGS='NX Raid Team ';WARG_FLEE=20
TARGETS=('LumberMill','OuterSlaughterHouse','RohanFarmMultiplayer','GondorFarmMultiplayer')      # these only ever stand on a plot
PLOTS=range(1,17);MOVE='TEAM_MOVE_TO_NEAREST_OBJECT_OF_TYPE_OWNED_BY_PLAYER';NEAR='SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER';FOE="<This Player's Enemy>"
def marker(c,team,obj='ThreatFinder'):
    """A team of one invisible object, to be created at a unit's position."""
    O=c.lib('ai_opposition');ts=O.teams()
    if any(d['teamName'][1]==team for d in ts):return
    like=next(d for d in ts if d['teamName'][1]=='Threat Finder - Center')
    O.set_teams(ts+[{**{k:v for k,v in like.items() if not k.startswith('teamGenericScriptHook')},'teamName':(3,team),'teamUnitType1':(3,obj)}])
    if obj!='ThreatFinder':c.mark(obj,'NX Events',90)                      # has build.py define the object
def markers(c):
    """An invisible object of this AI on every plot of the map: a place that teams can be measured from and sent to."""
    O=c.lib('ai_opposition')
    for k in PLOTS:marker(c,f'NX Raid Plot {k}')
    O.add(*[O.make(f'NX Raid Marker {k}',[ON+[('NAMED_NOT_DESTROYED',f'ECON_FLAG_{k}')]],[('CREATE_REINFORCEMENT_TEAM_AT_UNIT_POSITION',f'NX Raid Plot {k}',f'ECON_FLAG_{k}')],oneshot=True,hard_only=True) for k in PLOTS])
def claims(c,price=200):
    """The stock AI only builds on a plot from the script of its claim team, so a plot that anybody else took stays empty."""
    E=c.lib('ai_economy_execution');B=c.lib('lib_economy_behaviors')
    E.add(E.make('NX Raid Claim',[ON],[('CALL_SUBROUTINE',f'NX Raid Claim {k}') for k in PLOTS],every=2,hard_only=True),
          *[E.make(f'NX Raid Claim {k}',[[('NAMED_BASE_UNPACKABLE_FOR_PLAYER',f'ECON_FLAG_{k}',ME),('PLAYER_HAS_CREDITS',price,LE,ME)]],
                   [('NAMED_BASE_UNPACK',f'ECON_FLAG_{k}',f'AI_ECON_PLOT_{k}'),('INCREMENT_COUNTER',1,'nx_RaidClaims')],sub=True) for k in PLOTS])
    # The stock claim team guards its plot for 30 s and then disbands, and its battalion stands there for the rest of the game. Now it goes raiding.
    s=need(B,'be_Econ_Secure_LumberMill')
    if B.actions(s)[-2:]!=[('TEAM_GUARD_FOR_SECONDS',T,30),('TEAM_STOP_AND_DISBAND',T)]:raise ValueError('claim script changed')
    s.kids[-2:]=leafs(B,'ScriptAction',[('TEAM_GUARD_FOR_SECONDS',T,5),('TEAM_MERGE_INTO_TEAM',T,'NX Raid Foot'),('TEAM_SET_STATE','NX Raid Foot',FRESH)])
def route(c,m,n,team,flee,far,rest):
    """Scripts of raid team n, returned as (created, hooks). A trip is a sequential script: its next step runs when the team is idle.
    States: FRESH starts a trip, AI_ATTACKING on a trip, AI_HUNT fighting on the way, AI_RETREATING leaving a fight it would lose."""
    goal=f'NXRaidGoal{n}';marker(c,goal,goal);ref=f'NX_RAID_{n}';has=f'nx_RaidHas{n}';lost=f'nx_RaidLost{n}';name=lambda x:f'NX Raider {x} {n}'
    state=lambda s:('TEAM_STATE_IS',T,s);to=lambda s:('TEAM_SET_STATE',T,s);foes=lambda cmp,k:('TEAM_THREAT_LEVEL',T,cmp,float(k),200.0)
    again=('TEAM_SET_CUSTOM_STATE',T,'NX_RAID_GO',1);stop=('TEAM_STOP_SEQUENTIAL_SCRIPT',T)    # stop comes last: after it the engine has forgotten <This Team>
    def add(x,when,do,els=(),every=0):m.add(m.make(name(x),when,do,els=els,sub=True,every=every))
    add('New',ALWAYS,[to(FRESH),('INCREMENT_COUNTER',1,f'nx_RaidTeams{n}'),('SET_MILLISECOND_TIMER',f'nx_RaidRest{n}',float(rest))])
    add('Start',[[state(FRESH)]],[to('AI_ATTACKING'),('TEAM_SET_ATTITUDE',T,2),again,stop],every=1)
    # First any free plot. Then it walks to a marker laid on the building first: an attack order on a building out of sight is often refused, and the team stands still.
    add('Trip',ALWAYS,[(MOVE,T,'Economy_Flags','PlyrCivilian'),('TEAM_GUARD_FOR_SECONDS',T,3),('CALL_SUBROUTINE',name('Pick')),(MOVE,T,goal,ME),('CALL_SUBROUTINE',name('Strike')),('TEAM_GUARD_FOR_SECONDS',T,5),again])
    # The own base marker first: a name without an object of this player finds the object another AI has given that name.
    add('Pick',[[('COUNTER',has,EQ,1),('NAMED_NOT_DESTROYED',ref)]],[('NO_OP',)],els=[('SET_COUNTER',has,1),(NEAR,'BaseDefenseNode5',ME,team,ref),(NEAR,'NX Raid Targets',FOE,team,ref),('CALL_SUBROUTINE',name('Elsewhere')),('TEAM_DELETE',goal),('CREATE_REINFORCEMENT_TEAM_AT_UNIT_POSITION',goal,ref)])
    add('Strike',[[('NAMED_OWNED_BY_PLAYER',ref,ME)]],[('SET_COUNTER',has,0)],els=[('TEAM_ATTACK_NAMED',T,ref),('INCREMENT_COUNTER',1,'nx_RaidTrips')])
    add('Elsewhere',ALWAYS if far else [[('COUNTER',lost,EQ,1)]],[('SET_COUNTER',lost,0),('SET_RANDOM_COUNTER','nx_RaidFrom',1,16)]+[('CALL_SUBROUTINE',name(f'From {k}')) for k in PLOTS])
    for k in PLOTS:add(f'From {k}',[[('COUNTER','nx_RaidFrom',EQ,k)]],[(NEAR,'NX Raid Targets',FOE,f'NX Raid Plot {k}',ref)])
    add('Flee',[[state(s),foes(GE,flee)] for s in('AI_ATTACKING','AI_HUNT')],
        [to('AI_RETREATING'),('TEAM_SET_ATTITUDE',T,-3),('TEAM_SET_CUSTOM_STATE',T,'NX_RAID_GO',0),('TEAM_SET_CUSTOM_STATE',T,'NX_RAID_RUN',1),('SET_COUNTER',has,0),('SET_COUNTER',lost,1),('INCREMENT_COUNTER',1,'nx_RaidFlee'),stop],every=1)
    add('Run',[[('TEAM_HAS_CUSTOM_STATE',T,'NX_RAID_RUN')]],[('TEAM_SET_CUSTOM_STATE',T,'NX_RAID_RUN',0),('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',T,name('Away'))],every=1)
    add('Away',ALWAYS,[(MOVE,T,'NX Raid Haven',ME),('TEAM_SET_ATTITUDE',T,2),('TEAM_GUARD_FOR_SECONDS',T,2),to(FRESH)])
    add('Go',[[state('AI_ATTACKING'),('TEAM_HAS_CUSTOM_STATE',T,'NX_RAID_GO')]],[('TEAM_SET_CUSTOM_STATE',T,'NX_RAID_GO',0),('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',T,name('Trip'))],every=2)
    # Soldiers ordered onto a building let themselves be killed by the few who defend it. Not for creeps, and no hunt: it ends in a creep lair.
    add('Fight',[[state('AI_ATTACKING'),('TEAM_ATTACKED_BY_PLAYER',T,EN),foes(GE,3),foes(LT,flee)]],[to('AI_HUNT'),('TEAM_GUARD',T),('INCREMENT_COUNTER',1,'nx_RaidFights')],every=3)
    add('Fought',[[state('AI_HUNT'),foes(LT,3)]],[to(FRESH)],every=2)
    add('Stuck',[[state('AI_ATTACKING'),foes(LT,2)],[state('AI_HUNT')],[state('AI_RETREATING'),foes(LT,2)]],[to(FRESH)],every=60)       # a team that cannot reach its plot would try forever
    add('Few',[[state('AI_ATTACKING'),('EVAL_TEAM_HEALTH',T,LE,35)]],[('INCREMENT_COUNTER',1,'nx_RaidFew'),('TEAM_MERGE_INTO_TEAM',T,'AI Attack Hunt Team')],every=10)      # a handful of survivors makes room for a new team
    return name('New'),[name(x) for x in('Start','Flee','Run','Go','Fight','Fought','Stuck','Few')]
def apply(c,army=8,riders=11,rest=80,prio=100):
    e._signatures().setdefault(('ScriptAction','TEAM_ATTACK_NAMED'),(2,51,[(3,'s'),(14,'s')],b''))    # template 51 in script_engine.cpp
    markers(c);claims(c)
    L=c.lib('lib_object_lists');A=c.lib('ai_attack_execution')
    hordes=sorted({a[2] for s in L.scripts() for a in L.actions(s) if a[0]=='OBJECTLIST_ADDOBJECTTYPE' and a[2].endswith('Horde')})
    if len(hordes)<20:raise ValueError(hordes)
    lists={'NX Raid Targets':TARGETS,'NX Raid Army':hordes,'NX Raid Haven':('EconomyPlotFlag','EconomyPlotFlagMuliplayer','BaseDefenseNode5')}
    A.add(A.make('NX Raid Lists',ALWAYS,[('OBJECTLIST_ADDOBJECTTYPE',l,x) for l,xs in lists.items() for x in xs],oneshot=True))
    spare=lambda n:('PLAYER_HAS_OBJECT_COMPARISON',ME,GE,n,'NX Raid Army')          # a lost team is replaced, and riders are bought, only beside a main army
    for f,teams in TEAMS.items():
        m=c.faction(f);ts=m.teams();like=next(d for d in ts if d.get('teamOnCreateScript',(3,''))[1]=='b_Econ_Secure_LumberMill')
        like={k:v for k,v in like.items() if not k.startswith(('teamUnit','teamGenericScriptHook'))}
        wargs=[d for d in ts if d['teamName'][1].startswith(WARGS)];new=[]
        if f=='Isengard' and not wargs:raise ValueError('isengard makes no warg raid teams')
        for n,(name,(unit,size,bill,flee,far)) in enumerate(teams.items(),1):
            t=f'NX Raid {name}';start,h=route(c,m,n,t,flee,far,rest);cond=f'NX Raid BC {f} {name}'
            paid=[('COUNTER','g_Economy_Current_Money',GE,bill),('COUNTER_COUNTER','g_Economy_Current_Money',GE,'nx_TeamMoney')] if bill else []
            early=[[('COUNTER',f'nx_RaidTeams{n}',EQ,0)]] if name=='Foot' else []
            A.add(A.make(cond,[ON+paid+[('TIMER_EXPIRED',f'nx_RaidRest{n}'),('PLAYER_HAS_OBJECT_COMPARISON',EN,GE,1,'NX Raid Targets'),*w] for w in early+[[spare(riders if name=='Riders' else army)]]],[('NO_OP',)],sub=True))
            m.add(m.make(f'NX Raider Init {n}',ALWAYS,[('SET_COUNTER',f'nx_RaidTeams{n}',0),('SET_MILLISECOND_TIMER',f'nx_RaidRest{n}',5.0)],oneshot=True,hard_only=True))
            d={**like,'teamName':(3,t),'teamUnitType1':(3,unit),'teamUnitMinCount1':(1,size),'teamUnitMaxCount1':(1,size),'teamMaxInstances':(1,1),'teamProductionPriority':(1,prio),
               'teamProductionCondition':(3,cond),'teamOnCreateScript':(3,start),'teamIsAIRecruitable':(0,0),'teamInitialIdleSeconds':(1,0)}
            e.set_hooks(d,h);new.append(d)
        for n,d in enumerate(wargs,len(teams)+1):
            start,h=route(c,m,n,d['teamName'][1],WARG_FLEE,1,rest)
            d['teamOnCreateScript']=(3,start);e.set_hooks(d,h+[x for x in e.hooks(d) if not x.startswith('NX Raid')])
        m.set_teams(ts+new);c.say(f,'raid teams:',*[d['teamName'][1] for d in new+wargs])

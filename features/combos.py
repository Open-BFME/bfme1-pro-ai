from core import *
import re
DOC='combined battalions: a melee and a ranged battalion are trained as one team, and every waiting pair is merged at home; leftovers merge inside the attack teams'
ORDER=142
NEEDS=('openings','spend')
F,A,R,G='GondorFighterHorde','GondorArcherHorde','GondorRangerHorde','GondorTowerShieldGuardHorde'
P,Y='RohanPeasantHorde','RohanArcherHorde'
U,X,K='IsengardFighterHorde','IsengardUrukCrossbowHorde','IsengardPikemanHorde'
O,B='MordorFighterHorde','MordorArcherHorde'
COMBOS={'Gondor':('GondorFighterArcherComboHorde','GondorTowerArcherComboHorde','GondorFighterRangerComboHorde','GondorTowerRangerComboHorde'),
        'Rohan':('RohanPeasantArcherComboHorde',),'Isengard':('IsengardFighterCrossbowComboHorde','IsengardCrossbowPikemanComboHorde'),'Mordor':('MordorFighterArcherComboHorde',)}
KINDS={'Gondor':((F,G),(A,R)),'Rohan':((P,),(Y,)),'Isengard':((U,K),(X,)),'Mordor':((O,),(B,))}   # melee, ranged
# production: team -> (melee, ranged, most teams at once)
PAIRS={'Gondor':{'Attack - Infantry Team Base':(F,A,6),'Attack - Basic Team 4':(F,A,2),'Attack - Basic Team 5':(F,A,3),'Attack - Archer Team 4a':(F,A,1),'Attack - Archer Team 4':(F,R,1),'Attack - Archer Team 5':(F,R,2),
                 'Attack - Infantry Team 4':(F,A,1),'Attack - Infantry Team 5':(F,A,1),'Attack - Tower Guard Team 4':(G,A,2),'Attack - Tower Guard Team 5':(G,A,2),'Patrol Team Early Game':(F,A,2)},
       'Rohan':{'Attack - Peasant Team Base':(P,Y,6),'Attack - Basic Team 4':(P,Y,3),'Attack - Basic Team 5':(P,Y,2),'Attack - Archery Team Base':(P,Y,3),'Attack - Archery Team 4':(P,Y,2),'Attack - Archery Team 5':(P,Y,2),'Patrol Team Early Game':(P,Y,2),'Patrol Team Mid Game 01':(P,Y,1)},
       'Isengard':{'Attack - Basic Team':(U,X,6),'Attack - Archery Team Base':(U,X,3),'Attack - Pikemen Team Base':(K,X,3),'Attack - Archery Team 4':(U,X,1),'Patrol Team Early Game':(U,X,2),'Patrol Team Mid Game 01':(U,X,2),'Patrol Team Mid Game 02':(K,X,1)},
       'Mordor':{'Attack - Infantry Team 1':(O,B,8),'Attack - Archer Team 1':(O,B,3),'Attack - Archer Team 2':(O,B,2),'Patrol Team Early Game':(O,B,1)}}
# one-kind teams of the same units: only while the factory of the other kind is missing
ALONE={'Gondor':{'Attack - Basic Team Base':'GondorArcherRange','Attack - Archer Team Base':'GondorBarracks'},'Rohan':{'Attack - Basic Team Base':'RohanArcherRange'}}
BIG=('AI Attack Weakpoint - Infantry','AI Attack Weakpoint - Archers','AI Attack Hunt Team')
LIKE={'Gondor':'Attack - Basic Team 4','Rohan':'Attack - Peasant Team Base','Isengard':'Attack - Basic Team','Mordor':'Attack - Infantry Team 1'}   # the home army joins launches, answers alerts and buys upgrades like this team
M,W,D,H='NX Combine Melee','NX Combine Ranged','NX Combine Done','NX Combined'
JOIN=re.compile(r'b_AIAttack - Join Attack (Non)?Weakpoint - (Archers|Infantry)$')
def hooks(d):return [k for k in d if k.startswith('teamGenericScriptHook')]
def production(c,f,orcs,rohan):
    m=c.faction(f);At=c.lib('ai_attack_execution');most=dict(PAIRS[f]);alone=dict(ALONE.get(f,{}));ts=m.teams();every=sum(KINDS[f],())
    join=next(d[k] for d in ts if d['teamName'][1]==LIKE[f] for k in hooks(d) if JOIN.match(d[k][1]))
    for d in ts:
        n=d['teamName'][1];has=[u for u in every if u in(d[k][1] for k in d if k.startswith('teamUnitType'))]
        if has:                            # stock sends archers and soldiers to different attack teams, where they can never merge
            for k in hooks(d):
                if JOIN.match(d[k][1]):d[k]=join
        if n=='Creep Hunters':             # leaves at once and is never drawn into the pools, so it merges itself when all are out of the factory
            for i in(1,2):d[f'teamUnitMinCount{i}']=d[f'teamUnitMaxCount{i}']=(1,1)
            was=d['teamOnCreateScript'][1];d['teamOnCreateScript']=(3,f'NX Combine Hunters {f}')
            m.add(m.make(f'NX Combine Hunters {f}',ALWAYS,[('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',T,f'NX Combine Hunters Seq {f}')],sub=True),
                  m.make(f'NX Combine Hunters Seq {f}',ALWAYS,[('TEAM_IDLE_FOR_SECONDS',T,8)]+[('RECRUIT_COMBO_UNITS_FROM_TEAM',T,1,x,T) for x in COMBOS[f]]+[('CALL_SUBROUTINE',was)],sub=True))
        if n in most:
            a,b,k=most.pop(n);d['teamMaxInstances']=(1,k)
            for i,(u,lo) in enumerate(((a,1),(b,1),*(('<none>',0),)*5),1):
                if i<3 or f'teamUnitType{i}' in d:d[f'teamUnitType{i}']=(3,u);d[f'teamUnitMinCount{i}']=(1,lo);d[f'teamUnitMaxCount{i}']=(1,lo)
        elif n in alone:
            cond=d['teamProductionCondition'][1];src=next(l for l in(c.SK[f],m,At) if l.find(cond));new=f'NX BC - {n} Alone {f}'
            gs=[[(q[0],*q[1]) for q in(read(src,k) for k in g.kids)]+[('PLAYER_HAS_OBJECT_COMPARISON',ME,EQ,0,alone[n])] for g in groups(src.find(cond))];del alone[n]
            At.add(At.make(new,gs,[('NO_OP',)],sub=True));d['teamProductionCondition']=(3,new)
        elif f=='Mordor' and n=='Attack - Base Team':d['teamMaxInstances']=(1,orcs)
        if f=='Rohan' and n==LIKE[f]:d['teamProductionPriority']=(1,rohan)   # level with the Rohirrim, or no archer is ever trained
    if most or alone:raise ValueError((f,most,alone))
    m.set_teams(ts)
def home(c,f,prio,every):
    """Every few seconds one battalion of each kind is taken out of its waiting team, merged and put in the standing team H.
    Two pools, because an empty team recruits from anywhere but a team with units only within MaxRecruitDistance, which is 0."""
    m=c.faction(f);ts=m.teams();like=next(d for d in ts if d['teamName'][1]==LIKE[f]);melee,ranged=KINDS[f]
    seq=next(d for d in c.M['ai_initialize'].teams() if d['teamName'][1]=='AI Sequencer')
    army={k:v for k,v in like.items() if not k.startswith(('teamUnit','teamProductionCondition','teamOnCreateScript'))}
    m.set_teams(ts+[{**seq,'teamName':(3,n),'teamProductionPriority':(1,prio)} for n in(M,W,D)]+[{**army,'teamName':(3,H),'teamIsAIRecruitable':(0,1),'teamMaxInstances':(1,1)}])
    own=lambda u:('PLAYER_HAS_OBJECT_COMPARISON',ME,GE,1,u);call=lambda s:[('CALL_SUBROUTINE',f'NX Combine {s} {f}')]
    def step(name,when,do,els=()):return m.make(f'NX Combine {name} {f}',[[w] for w in when],do,els=els,sub=True)
    # RECRUIT_COMBO_UNITS_FROM_TEAM moves both battalions to the default team before it asks whether they may merge, and
    # they may not while they walk out of the factory (UNSELECTABLE). Whatever is not merged goes back to H the same
    # frame, so nobody waits in a pool; a pair that is refused for another reason goes hunting, or it would be tried forever.
    # A script may name only one team in its conditions: naming two makes it never run. Hence one step per team.
    count=lambda k:('COUNTER_MATH_VALUE',f'nx_c{k}',ADD,1);back=[('TEAM_MERGE_INTO_TEAM',M,H),('TEAM_MERGE_INTO_TEAM',W,H)]
    busy=lambda t:[('TEAM_SOME_HAVE_OBJECT_STATUS',t,x) for x in('UNSELECTABLE','IS_ATTACKING')]
    m.add(m.make(f'NX Combine {f}',[ON+[('SKIRMISH_PLAYER_FACTION',ME,f),own(a),own(b)] for a in melee for b in ranged],
                 [('TEAM_RECRUIT_UNITS',M,1,u) for u in melee]+[('TEAM_RECRUIT_UNITS',W,1,u) for u in ranged]+call('Both'),every=every,hard_only=True),
          step('Both',[('TEAM_HAS_UNITS',M)],call('Both 2'),back),step('Both 2',[('TEAM_HAS_UNITS',W)],call('Out'),back),
          step('Out',busy(M),[count('Busy')]+back,call('Out 2')),step('Out 2',busy(W),[count('Busy')]+back,call('Merge')),
          m.make(f'NX Combine Merge {f}',ALWAYS,[('TEAM_RECRUIT_UNITS_FROM_TEAM',M,1,u,W) for u in ranged]+[('RECRUIT_COMBO_UNITS_FROM_TEAM',D,1,x,M) for x in COMBOS[f]]+call('Done'),sub=True),
          step('Done',[('TEAM_HAS_UNITS',D)],[('TEAM_MERGE_INTO_TEAM',D,H),count('Pairs')]+call('Patrol'),[('TEAM_MERGE_INTO_TEAM',M,BIG[2]),('TEAM_MERGE_INTO_TEAM',W,BIG[2]),count('Refused')]),
          step('Patrol',[('TEAM_STATE_IS_NOT',H,'AI_DEFENDING')],[('TEAM_SET_STATE',H,'AI_DEFENDING'),('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',H,'b_AIAttack - Patrol Combat Areas')]))
def leftovers(c,f,threat):
    """A battalion that dies or changes formation leaves an empty, destroyed copy in its team until the end of the frame.
    Merging that copy crashes the game when it had a banner carrier. Scripts on a team run while such copies exist, scripts
    of a player run before any is made: so a player script merges the leftovers, and the stock script that does it on a team goes."""
    m=c.faction(f);have={d['teamName'][1] for d in m.teams()}
    if not have.issuperset(BIG):raise ValueError((f,have))
    m.add(*[m.make(f'NX Combine Leftovers {i} {f}',[ON+[('SKIRMISH_PLAYER_FACTION',ME,f),('TEAM_HAS_UNITS',t),('TEAM_THREAT_LEVEL',t,LT,float(threat),200.0)]],
                   [('RECRUIT_COMBO_UNITS_FROM_TEAM',t,5,x,t) for x in COMBOS[f]],every=5,hard_only=True) for i,t in enumerate(BIG)])
def apply(c,orcs=3,rohan=75,threat=20.0,prio=84,every=3,spears=1):
    global COMBOS,KINDS,PAIRS
    everything=COMBOS,KINDS,PAIRS
    if not spears:                         # pikes and Tower Guards stay single: only then have they the porcupine and the shield wall, and can guard others (native behaviour `pikes`)
        COMBOS={f:tuple(x for x in v if 'Pike' not in x and 'Tower' not in x) for f,v in COMBOS.items()}
        KINDS={f:(tuple(u for u in a if u not in(K,G)),b) for f,(a,b) in KINDS.items()}
        PAIRS={f:{t:v for t,v in d.items() if v[0] not in(K,G)} for f,d in PAIRS.items()}
    for f in FAC:production(c,f,orcs,rohan);home(c,f,prio,every);leftovers(c,f,threat)
    if edit_actions(c.lib('lib_formation_behaviors'),lambda n,p:('NO_OP',) if n=='RECRUIT_COMBO_UNITS_FROM_TEAM' else None)!=6:raise ValueError('stock combo scripts changed')
    hit=[]
    def one(n,ps):                         # the Rohirrim opening has no Archer Range before tech 2
        if n=='SET_COUNTER' and ps[0] in('g_PREDBUILD_MAX_ARCHERY','g_PREDBUILD_MAX_ARCHERY_TECH_LVL1'):hit.append(ps[0]);return (n,ps[0],1)
    edit_actions(c.SK['Rohan'],one,only={'a_Skirmish - Init Build - Cavalry'})
    if len(hit)!=2:raise ValueError(hit)
    COMBOS,KINDS,PAIRS=everything

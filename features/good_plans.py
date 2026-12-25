from core import *
from build import feature
DOC='Gondor and Rohan follow one plan at a time: 1 riders (Knights / Rohirrim in front of a small line), 2 a line of foot (soldiers and Tower Guards / peasants and Elves with twice the archers, no second stable); they start with 1 and change when the enemy shows pikes, trolls or cavalry, or stops showing them, and the production buildings are swapped to match'
ORDER=147                                 # nothing here or in good_heroes is Hard only: Easy and Medium use the same team and building conditions
NEEDS=('swap_buildings','openings','unit_mix','good_heroes')   # good_heroes turns nx_SaveMix into the team threshold
# nx_Plan 1 riders, 2 foot. nx_Anti: how much the enemies field that beats riders (pike battalions 2, trolls 2, cavalry battalions 1).
ANTI=(('IsengardPikemanHorde',2),('GondorTowerShieldGuardHorde',2),('MordorMountainTroll',2),('MordorMumakil',3),('IsengardWargRiderHorde',1),('RohanRohirrimHorde',1),('GondorKnightHorde',1),('MordorEasterlingHorde',2))
def apply(c,go=8,back=2,dwell=150,knights=3):
    S=feature('swap_buildings');Q=feature('sell_finished').condition;own=S.own
    riders,foot=('COUNTER','nx_Plan',EQ,1),('COUNTER','nx_Plan',EQ,2)
    D=c.lib('ai_desires')
    known=re_units();bad=[u for u,_ in ANTI if u not in known]
    if bad:raise ValueError(f'no such object: {bad}')
    good=lambda *w:[[*ON,('SKIRMISH_PLAYER_FACTION',ME,f),*w] for f in('Gondor','Rohan')]
    count=[('SET_COUNTER','nx_Anti',0)]
    for u,w in ANTI:count+=[('SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER',u,EN,'nx_AntiN'),('COUNTER_MATH_VALUE','nx_AntiN',MUL,w),('COUNTER_MATH_COUNTER','nx_Anti',ADD,'nx_AntiN')]
    start=('SET_MILLISECOND_TIMER','nx_PlanHold',float(dwell))
    D.add(D.make('NX Plan - Start',good(),[('SET_COUNTER','nx_Plan',1),('SET_COUNTER','nx_PlanChanges',0),start],oneshot=True),
          D.make('NX Plan - Count',good(),count,every=10),
          D.make('NX Plan - To Foot',good(riders,('TIMER_EXPIRED','nx_PlanHold'),('COUNTER','nx_Anti',GE,go)),[('SET_COUNTER','nx_Plan',2),('INCREMENT_COUNTER',1,'nx_PlanChanges'),start],every=10),
          D.make('NX Plan - To Riders',good(foot,('TIMER_EXPIRED','nx_PlanHold'),('COUNTER','nx_Anti',LE,back)),[('SET_COUNTER','nx_Plan',1),('INCREMENT_COUNTER',1,'nx_PlanChanges'),start],every=10))
    # Buildings. The stock scripts put up two Barracks next to the Stable whatever the AI is doing. The caps keep the stock builder
    # from ranking a building the plan does not want above the farms (it then builds neither).
    G,H=c.faction('Gondor'),c.faction('Rohan')
    for n in('a_BB - Barracks 1','a_BB - Barracks 2'):Q(G,n,foot)      # the stock builder already places the first one, and both at once made two
    for n in('a_BB - Stable 1','g_PredBuild - Build Cavalry Building'):Q(G,n,riders)
    Q(H,'a_BB - Archer Range 2',foot)
    for n in('a_BB - Stables 1','a_BB - Stables 2','a_BB - Stables 3','g_PredBuild - Build Cavalry Building','g_PredBuild - Build Artillery Building'):Q(H,n,riders)
    cap=lambda what,n:[('SET_COUNTER',f'g_PREDBUILD_MAX_{what}{s}',n) for s in('','_TECH_LVL1','_TECH_LVL2','_TECH_LVL3')]
    def caps(m,f,when,*lists):m.add(m.make(f'NX Plan - {f} Caps {when[3]}',[ON+[('SKIRMISH_PLAYER_FACTION',ME,f),when]],sum(lists,[]),every=5))
    caps(G,'Gondor',riders,cap('INFANTRY',1),cap('CAVALRY',2),cap('ARTILLERY',1));caps(G,'Gondor',foot,cap('INFANTRY',2),cap('CAVALRY',0),cap('ARTILLERY',1))
    caps(H,'Rohan',riders,cap('CAVALRY',2),cap('ARCHERY',1),cap('ARTILLERY',0));caps(H,'Rohan',foot,cap('CAVALRY',0),cap('ARCHERY',2),cap('ARTILLERY',0))
    # The stock builder wants 1,200-2,500 in the bank from tech 2 on, so the plan's second building is placed here. 45 s: a building
    # under construction does not count as owned.
    def second(m,f,when,b,price,*more):
        m.add(m.make(f'NX Plan - Second {b}',[ON+[('SKIRMISH_PLAYER_FACTION',ME,f),when,('COUNTER','AI_Tech_Level',GE,2),('COUNTER','nx_Swap',EQ,0),own(LT,2,b),S.credits(price),
                     ('CAN_BUILD_AT_BASE',ME,S.SITE),*S.CALM,*more]],[('BUILD_BASE_BUILDING',b,S.SITE,'NX_BUILT')],every=45))
    second(G,'Gondor',riders,'GondorStable',1200,('COUNTER','AI_Tech_Level',GE,3),('COUNTER','nx_Hero',EQ,0));second(G,'Gondor',foot,'GondorBarracks',300);second(H,'Rohan',foot,'RohanArcherRange',300)
    # Knights cost 800 and the cheapest team that fits is bought first, so once a line of foot stands the riders plan saves for them.
    A=c.lib('ai_attack_execution')
    A.add(A.make('NX BC - Plan Knights',[ON+[('FLAG','AI_Attack_On',1),riders,('COUNTER','g_Economy_Current_Money',GE,800)]],[('NO_OP',)],sub=True))
    ts=G.teams();k=[d for d in ts if d['teamName'][1]=='Attack - Cavalry Team Base']
    if len(k)!=1 or k[0]['teamUnitType1'][1]!='GondorKnightHorde':raise ValueError('Gondor cavalry team changed')
    k[0].update(teamProductionCondition=(3,'NX BC - Plan Knights'),teamProductionPriority=(1,70),teamMaxInstances=(1,4));G.set_teams(ts)
    G.add(G.make('NX Plan - Save For Knights',[ON+[('SKIRMISH_PLAYER_FACTION',ME,'Gondor'),riders,own(GE,1,'GondorStable'),own(GE,3,'GondorArcherHorde'),own(GE,3,'GondorFighterHorde'),own(LT,knights,'GondorKnightHorde')],
        ON+[('SKIRMISH_PLAYER_FACTION',ME,'Gondor'),riders,own(GE,1,'GondorStable'),own(GE,3,'GondorFighterArcherComboHorde'),own(LT,knights,'GondorKnightHorde')]],
                 [('SET_COUNTER','nx_SaveMix',450)],els=[('SET_COUNTER','nx_SaveMix',0)],every=5))
    range1=own(GE,1,'GondorArcherRange')
    S.rotate(c,'Gondor','StableToBarracks','GondorStable','GondorBarracks',300,[[foot,range1,own(LT,2,'GondorBarracks')]],full=False)
    S.rotate(c,'Gondor','StableToRange','GondorStable','GondorArcherRange',300,[[foot,own(GE,2,'GondorBarracks'),own(LT,2,'GondorArcherRange')]],full=False)
    S.rotate(c,'Gondor','RangeToStable','GondorArcherRange','GondorStable',800,[[riders,('COUNTER','nx_PlanChanges',GE,1),own(EQ,0,'GondorStable')]],keep=1,full=False)
    S.rotate(c,'Gondor','BarracksToStable','GondorBarracks','GondorStable',800,[[riders,('COUNTER','nx_PlanChanges',GE,1),range1,own(LT,2,'GondorStable')]],keep=1,full=False)
    S.rotate(c,'Rohan','StableToRange','RohanStable','RohanArcherRange',300,[[foot,own(GE,1,'RohanArcherRange'),own(LT,2,'RohanArcherRange')]],full=False)
    S.rotate(c,'Rohan','RangeToStable','RohanArcherRange','RohanStable',650,[[riders,own(LT,2,'RohanStable')]],keep=1,full=False)
    # Rohan's riders are saved for by unit_mix; the foot plan neither saves for them nor buys more than the plan needs.
    M=c.lib('ai_attack_execution');Q(M,'NX BC - Rohirrim',riders);Q(H,'NX - Save For RohanRohirrimHorde',riders)
def re_units():
    import re
    return {n for p in INI.glob('**/*.ini') for n in re.findall(r'^(?:Object|ChildObject)\s+(\S+)',p.read_text('latin1'),re.M)}

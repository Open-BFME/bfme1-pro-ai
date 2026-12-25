from core import *
from build import feature
DOC='Isengard builds the economy its plan needs (Furnaces: cheaper upgrades; Slaughterhouses only with wargs), Lurtz, Sharku and Saruman; Uruk, crossbow and pike army, or warg teams that each raid another enemy plot'
ORDER=139
NEEDS=('evil_plans','swap_buildings')
def apply(c,econ=4,crossbows=5,pikes=4,raids=3,lurtz=8,cap=25,berserkers=6,rich=2500,ballistae=2):
    P=feature('evil_plans');bc,tune,own,money,plan,here,place=P.bc,P.tune,P.own,P.money,P.plan,P.here,P.place
    I=c.faction('Isengard');F='Isengard';SITE='AI_CURRENT_CONSTRUCTION_SITE'
    # --- buildings: the stock builder asks for a Slaughterhouse below tech 2 and a Furnace above, whatever the army is
    for kind,want in(('Slaughterhouse',(plan(2),own(GE,1,'IsengardWargPit'))),('Furnace',(('COUNTER','nx_EvPlan',NE,2),))):
        n=f'g_PredBuild - Build Economy Building {kind}';s=need(I,n)
        if [read(I,k)[0] for k in groups(s)[0].kids]!=['COUNTER','CAN_BUILD_AT_BASE']:raise ValueError(n)
        I.replace(n,I.make(n,[[*want,('CAN_BUILD_AT_BASE',ME,SITE)]],I.actions(s),sub=True))
    few=('COUNTER','g_PredBuild_Economy_Building_Count',LT,econ);pit=own(GE,1,'IsengardUrukPit');free=('COUNTER','nx_Save',EQ,0)
    place(c,F,'Furnace',600,[plan(1),few,pit,free],wait=40.0)
    place(c,F,'SlaughterHouse',600,[plan(2),few,own(GE,1,'IsengardWargPit'),free],wait=40.0)
    place(c,F,'IsengardWargPit',800,[plan(2),own(EQ,0,'IsengardWargPit')])
    t='nx_EvWaitIsengardWargPit'           # place() waits for the same timer, so only one of them puts up a pit
    feature('swap_buildings').rotate(c,F,'FurnaceToWargPit','Furnace','IsengardWargPit',800,[[plan(2),own(EQ,0,'IsengardWargPit'),('TIMER_EXPIRED',t)]],keep=2,also=[('SET_MILLISECOND_TIMER',t,120.0)])
    # the map is won back: the Warg Pit's plot goes to a third Uruk Pit
    feature('swap_buildings').rotate(c,F,'WargPitToUrukPit','IsengardWargPit','IsengardUrukPit',300,[[plan(1),('COUNTER','nx_EvLead',LE,-2)]],full=False)
    feature('swap_buildings').rotate(c,F,'SlaughterhouseToFurnace','SlaughterHouse','Furnace',350,[[plan(1)]],full=False)
    # --- the Uruk army. Fighters take 40 command points a battalion, crossbows, pikes and wargs 30, a Berserker 4, a ballista 15
    I.add(I.make('NX Ev - Pike List',ALWAYS,[('OBJECTLIST_ADDOBJECTTYPE','NX Ev Pikes',x) for x in('IsengardPikemanHorde','IsengardPikemanHordePorcupine','IsengardCrossbowPikemanComboHorde')],oneshot=True,hard_only=True))
    tune(c,F,'Attack - Archery Team Base',bc(c,'NX Ev BC - Crossbows',[P.AFFORD,('COUNTER','nx_EvCav',LT,3)],[P.AFFORD,own(GE,3,'NX Ev Pikes')]),65,crossbows)      # pikes first against cavalry
    tune(c,F,'Attack - Pikemen Team Base',bc(c,'NX Ev BC - Pikes',[P.AFFORD,('COUNTER','g_PredBuild_Cavalry_Building_Count',GE,1)]),65,pikes)
    tune(c,F,'Attack - Basic Team',most=4)
    tune(c,F,'Attack - Berserker Team',bc(c,'NX Ev BC - Berserkers',[money(rich),own(LT,berserkers,'IsengardBeserker')]),85)
    tune(c,F,'Attack - Artillery Team Base',bc(c,'NX Ev BC - Ballistae',[money(rich),own(LT,ballistae,'IsengardBallista')]),80)
    never=bc(c,'NX Ev BC - Never I',[('FLAG','nx_EvNever',1)])
    for t in('Attack - Cavalry Team Base','Attack - Cavalry Team 4','Attack - Cavalry Team 5','Patrol Team Late Game 01'):tune(c,F,t,never)
    # --- raids: one battalion a team, each reaching the enemy's plots from another side, so they hit different ones
    MOVE='TEAM_MOVE_TO_NEAREST_OBJECT_OF_TYPE_OWNED_BY_PLAYER';A=c.lib('ai_attack_execution')
    ride=bc(c,'NX Ev BC - Raid',[plan(2),money(700)]);join=A.actions(need(A,'b_AIAttack - Join Attack Weakpoint - Cavalry'))
    for k,via in enumerate((None,'Flank3','Backdoor3')[:raids],1):
        I.add(I.make(f'NX Raid Route {k}',ALWAYS,[('TEAM_STOP',T),('TEAM_SET_STATE',T,'AI_ATTACKING'),('TEAM_APPLY_ATTACK_PRIORITY_SET',T,'Anti_Economy')]
                     +([(MOVE,T,via,EN)] if via else [])+[(MOVE,T,'Economy_Flags',EN),('TEAM_HUNT',T)],sub=True),
              I.make(f'NX Raid {k}',[[plan(2)]],[('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',T,f'NX Raid Route {k}')],sub=True,every=50),
              I.make(f'NX Raid Go {k}',ALWAYS,[('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',T,f'NX Raid Route {k}'),('INCREMENT_COUNTER',1,'nx_EvRaids')],sub=True))
        P.clone(c,F,'Attack - Cavalry Team Base',f'NX Raid Team {k}','IsengardWargRiderHorde',ride,90,[f'NX Raid {k}','NX Raid Over','b_Warg - Howl on Attack','NX - Buy Isengard'],f'NX Raid Go {k}')
    I.add(I.make('NX Raid Over',[[plan(1),('FLAG','lf_Launch_Attack',1)]],join,sub=True))
    # --- heroes, each saved for. nx_Save is added to what every team and upgrade must leave in the bank (400)
    tune(c,F,'Hero - Lurtz',bc(c,'NX Ev BC - Lurtz',[money(1300)]),110,teamUnitMinCount2=(1,0),teamUnitMaxCount2=(1,0))
    tune(c,F,'Hero - Saruman',bc(c,'NX Ev BC - Saruman',[money(6000)]),110,teamUnitMinCount2=(1,0),teamUnitMaxCount2=(1,0))
    P.clone(c,F,'Attack - Basic Team','Hero - Sharku','IsengardSharku',bc(c,'NX Ev BC - Sharku',[money(1700)]),105,
            ['g_Attack - Count This Team As Attacker']+([] if c.has('heroes_with_army') else ['b_AIAttack - Join Attack Weakpoint - Infantry','b_Defense - Respond to Main Base Alert',"b_AIAttack - Retreat if can't path to attacker"]))
    army=('COUNTER','nx_EvHorde',GE,lurtz);capped=('COUNTER','g_Attack_Command_Point_Available',LE,cap)
    L,nopit=own(GE,1,'IsengardLurtz'),own(EQ,0,'IsengardWargPit');wargs=lambda cmp:own(cmp,raids,'IsengardWargRiderHorde')
    P.no_research_while_saving(c,F)
    # the last one that applies wins: wargs, their pit (a swap for a Furnace wants 1,100 in the bank), Lurtz, then Sharku (at the cap, or to lead the wargs)
    want=[('Wargs',350,[plan(2),army,wargs(LT)]),('Pit',750,[plan(2),army,nopit]),('Lurtz',900,[own(EQ,0,'IsengardLurtz'),army,plan(1)],[own(EQ,0,'IsengardLurtz'),army,wargs(GE)]),('Sharku',1300,[L,own(EQ,0,'IsengardSharku'),army,plan(1),capped],[L,own(EQ,0,'IsengardSharku'),plan(1),('COUNTER','nx_EvHorde',GE,lurtz+3)],[L,own(EQ,0,'IsengardSharku'),army,plan(2),wargs(GE)])]
    I.add(I.make('NX Ev - Saving',[here(F)],[('SET_COUNTER','nx_Save',0),*[('CALL_SUBROUTINE',f'NX Ev - Save {n}') for n,*_ in want]],every=2,hard_only=True),
          *[I.make(f'NX Ev - Save {n}',when,[('SET_COUNTER','nx_Save',x)],sub=True) for n,x,*when in want])

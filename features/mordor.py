from core import *
from build import feature
DOC='Mordor musters trolls and a Drummer Troll at home and sends them as one band with the orc push; Gothmog early; Nazgul only beside a Witch-king, who flies with the army; against cavalry a Haradrim Palace and Mumakil'
ORDER=139
NEEDS=('evil_plans','swap_buildings')
BAND='NX Troll Band';ARMY={1:'AI Attack Weakpoint - Cavalry',2:'AI Attack Weakpoint - Infantry',3:'AI Attack Hunt Team'}
def more(team,n,kind):
    # The engine has this condition the wrong way round (ScriptConditionsTeamCompare.cpp): it is true when the team holds MORE than n.
    return ('TEAM_HAS_FEWER_THAN_X_UNITS_WITH_KINDOF',team,n,kind)
def apply(c,band=5,alive=8,econ=4,mumakil=2,haradrim=6,pits=3,room=30,horde=12,king=1,gather=12.0,patience=60.0):
    P=feature('evil_plans');bc,tune,own,money,plan,here,place=P.bc,P.tune,P.own,P.money,P.plan,P.here,P.place
    M=c.faction('Mordor');SK=c.SK['Mordor'];F='Mordor'
    # --- the band: every troll joins one team that guards the base until it is `band` strong; the launch that finds it ready takes it along
    ts=M.teams();d=dict(next(d for d in ts if d['teamName'][1]==ARMY[1]));d['teamName']=(3,BAND);d['teamOnCreateScript']=(3,'')
    for i in range(32):d.pop(f'teamGenericScriptHook{i}',None)
    e.set_hooks(d,['NX Trolls March','b_Defense - Respond to Main Base Alert','b_Defend Base Defense Node 5 Resumeable']);M.set_teams(ts+[d])
    join=c.lib('ai_attack_execution');go=join.actions(need(join,'b_AIAttack - Join Attack Weakpoint - Cavalry'))
    M.add(M.make('NX Troll Muster',ALWAYS,[('TEAM_MERGE_INTO_TEAM',T,BAND),('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',BAND,'be_Defend Base Defense Node 5'),('TEAM_SET_STATE',BAND,'AI_DEFENDING')],sub=True),
          M.make('NX Trolls March',[[('FLAG','lf_Launch_Attack',1),('FLAG','nx_TrollsReady',1)]],go+[('CALL_SUBROUTINE','NX Trolls No Wait'),('INCREMENT_COUNTER',1,'nx_EvTrollWaves'),c.mark('NXEvTrollWave','NX Events',90)],sub=True),
          # rally holds a push 80 s outside the enemy base for the allies; with one enemy there is no ally, and in two games the band died waiting there
          M.make('NX Trolls No Wait',[[('COUNTER','nx_Enemies',EQ,1)]],[('SET_COUNTER','nx_RallyLeft',30)],sub=True),
          # a full band leaves once the last troll has walked from the cage to the others; one troll short, after `patience` s
          M.make('NX Trolls Ready',[here(F)],[('SET_FLAG','nx_TrollsReady',0),('SET_COUNTER','nx_EvReady',0),('CALL_SUBROUTINE','NX Trolls Full'),('CALL_SUBROUTINE','NX Trolls Nearly')],every=2,hard_only=True),
          *[x for n,k,w in(('Full',band-1,gather),('Nearly',band-2,patience)) for x in(
              M.make(f'NX Trolls {n}',[[more(BAND,k,'TROLL')]],[('CALL_SUBROUTINE',f'NX Trolls {n} Go')],els=[('SET_MILLISECOND_TIMER',f'nx_Ev{n}',float(w))],sub=True),
              M.make(f'NX Trolls {n} Go',[[('TIMER_EXPIRED',f'nx_Ev{n}')]],[('SET_FLAG','nx_TrollsReady',1),('SET_COUNTER','nx_EvReady',1)],sub=True))])
    s=need(SK,'a_Launch - Launch Attack - Hard')     # a full band does not wait for the orcs' own reasons to attack, only for the regroup pause
    g=SK.make('x',[ON+[('FLAG','AI_Attack_On',1),('TIMER_EXPIRED','nx_Regroup'),('FLAG','nx_TrollsReady',1)]],[('NO_OP',)]).kids[0]
    s.kids.insert(len(groups(s)),g)
    few=own(LT,alive,'MordorMountainTroll');muster=dict(teamOnCreateScript=(3,'NX Troll Muster'),teamIsAIRecruitable=(0,0),teamInitialIdleSeconds=(1,0));noking=('COUNTER','nx_EvKing',EQ,0)
    trolls=bc(c,'NX Ev BC - Trolls',[money(1200),few,noking])
    for t in('Attack - Troll Team 1','Attack - Troll Team 2'):tune(c,F,t,trolls,95,2,**muster,teamUnitMaxCount1=(1,1))
    tune(c,F,'Attack - Drummer Troll',bc(c,'NX Ev BC - Drummer',[money(1300),noking,own(LT,1,'MordorDrummerTroll'),own(GE,3,'MordorMountainTroll')]),96,1,**muster)
    never=bc(c,'NX Ev BC - Never',[('FLAG','nx_EvNever',1)])
    for t in('Patrol Team Late Game 01','Patrol Team Mid Game 03','Patrol Team Mid Game 02'):tune(c,F,t,never)      # these send single trolls and Mumakil out on patrol
    for t in('Attack - Troll Team 1','Attack - Troll Team 2','Attack - Drummer Troll'):
        ts=M.teams();d=next(d for d in ts if d['teamName'][1]==t);e.set_hooks(d,[]);M.set_teams(ts)
    # Orcs are free and fill every command point within seconds; a troll needs 15. The orcs only wait while a troll can be paid for.
    tune(c,F,'Attack - Base Team',bc(c,'NX Ev BC - Orcs',[own(EQ,0,'MordorTrollCage')],[('COUNTER','g_Attack_Command_Point_Available',GT,20)],[('COUNTER','g_Economy_Current_Money',LT,1200)],[own(GE,alive,'MordorMountainTroll')]))
    # Orcs cost nothing, so the second orc team, which stock only builds with money in the bank, also comes while the bank is being saved.
    # combos turns that team into orcs with archers, which do cost money.
    if not c.has('combos'):tune(c,F,'Attack - Infantry Team 1',bc(c,'NX Ev BC - Orcs 2',[('COUNTER_COUNTER','g_Opposition_Archers',GE,'g_OPPOSITION_ARCHERS_LOW'),P.AFFORD],[('COUNTER','nx_Save',GE,1),('COUNTER','nx_Save',LT,10000),('COUNTER','g_Attack_Command_Point_Available',GT,20)]))
    # What the paid teams and the research leave in the bank. Free orcs come whatever this says, and it only starts at `horde` battalions and pits:
    # an earlier version saved from the start, fielded 25-100 fewer soldiers by minute 7 and lost a game that way.
    # At the command-point cap paid battalions refill every freed point first, so while a troll can be paid for they wait altogether.
    # After `king` troll waves, unless the enemy holds more of the map, everything goes to the Witch-king (8,000), who leads trolls and orcs alike (range 500, half the damage taken, half again dealt).
    cage=own(GE,1,'MordorTrollCage');noWK=own(EQ,0,'MordorWitchKingOnFellBeast')
    M.add(M.make('NX Ev - King Init',ALWAYS,[('SET_COUNTER','nx_EvKingAt',king),('SET_COUNTER','nx_EvTrollWaves',0)],oneshot=True,hard_only=True),
          M.make('NX Ev - Saving',[here(F)],[('SET_COUNTER','nx_EvKing',0),('SET_COUNTER','nx_Save',0),
                 *[('CALL_SUBROUTINE',f'NX Ev - Save {x}') for x in('Trolls','King','Room')]],every=2,hard_only=True),
          M.make('NX Ev - Save Trolls',[[few,('COUNTER','nx_EvReady',EQ,0),('COUNTER','nx_EvHorde',GE,horde)]],[('SET_COUNTER','nx_Save',800)],sub=True),
          M.make('NX Ev - Save King',[[noWK,('COUNTER_COUNTER','nx_EvTrollWaves',GE,'nx_EvKingAt'),('COUNTER','nx_EvHorde',GE,horde),x] for x in(('COUNTER','nx_EvLead',LE,0),money(4000))],[('SET_COUNTER','nx_EvKing',1),('SET_COUNTER','nx_Save',7600)],sub=True),
          M.make('NX Ev - Save Room',[[cage,few,noking,money(1200),('COUNTER','g_Attack_Command_Point_Available',LE,room)]],[('SET_COUNTER','nx_Save',20000)],sub=True),
          M.make('NX Ev - King Here',[here(F)+[own(GE,1,'MordorWitchKingOnFellBeast')]],[('SET_COUNTER_TO_COUNTER','nx_EvKingAt','nx_EvTrollWaves'),('COUNTER_MATH_VALUE','nx_EvKingAt',ADD,king)],every=5,hard_only=True))
    P.no_research_while_saving(c,F)
    # --- buildings. Slaughterhouses are right for Mordor: they make trolls cheaper (10-30%)
    caps={'g_PREDBUILD_MAX_ECON':econ,'g_PREDBUILD_MAX_ECON_TECHLVL1':econ,'g_PREDBUILD_MAX_ECON_TECHLVL2':econ,'g_PREDBUILD_MAX_ECON_TECHLVL3':econ,
          **{f'g_PREDBUILD_MAX_{k}{x}':0 for k in('ARCHERY','CAVALRY') for x in('','_TECH_LVL1','_TECH_LVL2','_TECH_LVL3')}};hit=set()
    def lower(n,ps):
        if n=='SET_COUNTER' and ps[0] in caps:hit.add(ps[0]);return (n,ps[0],caps[ps[0]])
    edit_actions(SK,lower,only={'g_Init - Initialize Predictive Building Values','a_Skirmish - Init Build - Orc Rush '})
    if hit!=set(caps):raise ValueError(set(caps)-hit)
    place(c,F,'MordorTrollCage',1200,[own(GE,2,'MordorOrcPit'),own(EQ,0,'MordorTrollCage')])
    # a full base gives the cage the plot of a building it can spare: the third Orc Pit, then the Haradrim Palace of an ended plan
    swap=feature('swap_buildings').rotate;t='nx_EvWaitMordorTrollCage';nocage=[own(EQ,0,'MordorTrollCage'),own(GE,2,'SlaughterHouse'),('TIMER_EXPIRED',t)];once=[('SET_MILLISECOND_TIMER',t,120.0)]      # place() waits for the same timer, so only one of them puts up a cage
    swap(c,F,'PalaceToCage','MordorHaradrimPalace','MordorTrollCage',1200,[[*nocage,plan(1)]],also=once)
    swap(c,F,'PitToCage','MordorOrcPit','MordorTrollCage',1200,[nocage],keep=2,also=once)
    place(c,F,'MordorHaradrimPalace',300,[plan(2),own(EQ,0,'MordorHaradrimPalace')])
    place(c,F,'MordorMumakilPen',1200,[plan(2),own(GE,1,'MordorHaradrimPalace'),own(EQ,0,'MordorMumakilPen')])
    place(c,F,'MordorOrcPit',400,[own(LT,pits,'MordorOrcPit'),cage,('COUNTER','AI_Tech_Level',GE,2)])
    # --- plan 2
    tune(c,F,'Attack - Haradrim Team Base',bc(c,'NX Ev BC - Haradrim',[plan(2),P.AFFORD,own(LT,haradrim,'MordorHaradrimHorde')]),70,4,libs=2)
    tune(c,F,'Attack - Mumakil - Haradrim Team',bc(c,'NX Ev BC - Mumakil',[money(1500),own(LT,mumakil,'MordorMumakil')]),97,2,teamUnitMinCount2=(1,0),teamUnitMaxCount2=(1,0))
    # --- heroes
    tune(c,F,'Hero - Witch King',bc(c,'NX Ev BC - Witch King',[money(8000)]),110)
    tune(c,F,'Hero - Nasgul',bc(c,'NX Ev BC - Nazgul',[money(5250),own(GE,1,'MordorWitchKingOnFellBeast')]),105)
    escort=c.has('heroes_with_army')               # that feature keeps ground heroes and the Witch-king beside the army; without it Gothmog marches in the orc team
    P.clone(c,F,'Attack - Infantry Team 1','Hero - Gothmog','MordorGothmogMultiplayer',bc(c,'NX Ev BC - Gothmog',[money(1000),noking,cage,own(EQ,0,'MordorMountainTroll')],[money(1000),noking,own(GE,3,'MordorMountainTroll')]),100,
            ['g_Attack - Count This Team As Attacker']+([] if escort else ['b_Defense - Respond to Main Base Alert','b_AIAttack - Join Attack Weakpoint - Infantry',"b_AIAttack - Retreat if can't path to attacker"]),'NX Fly Home')
    fly=[f'NX Fly {k}' for k in(0,1,2,3)]
    for t in('Hero - Witch King','Hero - Nasgul')[escort:]:
        P.rehook(c,F,t,['b_AIAttack - Center - Hero','b_AIAttack - Flank - Hero','b_AIAttack - Backdoor - Hero','b_Attack - React to Being Attacked While AI_ATTACING','b_Defense - Respond to Alert',
                        'b_AIAttack - Respond to Being Attacked While AI_PATROLLING','b_AIAttack - Resume Patrolling After AI_PATROLLING_HUNT'],fly)
        tune(c,F,t,teamOnCreateScript=(3,'NX Fly Home'))
    for t in('Hero - Witch King','Hero - Nasgul'):tune(c,F,t,teamIsAIRecruitable=(0,0))
    # which body of troops the riders cover: the marching trolls, else the marching orcs, else the hunt team while it is an army
    M.add(M.make('NX Fly - Where',[here(F)],[('SET_COUNTER','nx_EvArmy',0),('CALL_SUBROUTINE','NX Fly - Hunt'),('CALL_SUBROUTINE','NX Fly - Orcs'),('CALL_SUBROUTINE','NX Fly - Trolls')],every=3,hard_only=True),
          M.make('NX Fly - Hunt',[[more(ARMY[3],25,'INFANTRY')]],[('SET_COUNTER','nx_EvArmy',3)],sub=True),
          M.make('NX Fly - Orcs',[[('TEAM_HAS_UNITS',ARMY[2])]],[('SET_COUNTER','nx_EvArmy',2)],sub=True),
          M.make('NX Fly - Trolls',[[('TEAM_HAS_UNITS',ARMY[1])]],[('SET_COUNTER','nx_EvArmy',1)],sub=True),
          M.make('NX Fly Home',ALWAYS,[('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',T,'be_Defend Base Defense Node 5')],sub=True),
          M.make(fly[0],[[('COUNTER','nx_EvArmy',EQ,0)]],[('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',T,'be_Defend Base Defense Node 5')],sub=True,every=10),
          *[M.make(fly[k],[[('COUNTER','nx_EvArmy',EQ,k)]],[('TEAM_STOP_SEQUENTIAL_SCRIPT',T),('TEAM_GUARD_TEAM',T,ARMY[k])],sub=True,every=6) for k in(1,2,3)])

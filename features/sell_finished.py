from core import *
from build import feature
DOC='the Armory or Forge is sold once its last upgrade is researched and its plot goes to a production building (battalions buy the upgrades without it); Rohan gives up one outlying farm for an Ent Moot from minute `moot` (0: never)'
ORDER=148                                 # after upgrades (20) and openings (140), whose scripts it reads
NEEDS=('swap_buildings','upgrades')
# The button that upgrades a battalion only asks for the player's research (NeededUpgrade = Upgrade_Technology...), not for the building.
HALL={'Gondor':('GondorForge',('BasicTraining','HeavyArmor','ForgedBlades')),
      'Rohan':('RohanArmory',('BasicTraining','HeavyArmor','ForgedBlades')),
      'Isengard':('IsengardArmory',('BasicTraining','HeavyArmor','ForgedBlades','FireArrows'))}
def condition(m,name,*more):
    """Add conditions to every OR group of a stock script."""
    for g in groups(need(m,name)):g.kids+=[m._leaf('Condition',x) for x in more]
def apply(c,isengard='Furnace',moot=10,plots=2):
    S=feature('swap_buildings');U=c.lib('ai_upgrade_execution');own=S.own;done=('COUNTER','nx_HallDone',EQ,1)
    # The engine hands each "research finished" event out once, so this is the only place that reads it: nx_Tech_Done counts the
    # hall's own upgrades, nx_Tech_Any all of them (good_heroes takes turns with research).
    for f,L in feature('upgrades').TECH.items():
        for t,_ in L:
            hall=f in HALL and t in HALL[f][1]
            U.add(U.make(f'NX Sell - {f} {t} Done',[ON+[('SKIRMISH_PLAYER_FACTION',ME,f),S.built_upgrade(f'Upgrade_Technology{f}{t}')]],
                         [('INCREMENT_COUNTER',1,x) for x in('nx_Tech_Any',)+(('nx_Tech_Done',) if hall else ())],oneshot=True,hard_only=True))
    for f,(hall,techs) in HALL.items():
        # 99: the stock builder puts the upgrade building back whenever there is none
        U.add(U.make(f'NX Sell - {f} Hall Done',[ON+[('SKIRMISH_PLAYER_FACTION',ME,f),('COUNTER','nx_Tech_Done',GE,len(techs))]],
                     [('SET_COUNTER','nx_HallDone',1),('SET_COUNTER','g_PREDBUILD_UPGRADE_BUILDING_TECH_LVL',99)],oneshot=True,hard_only=True))
    # Gondor's stock builder alternates Farm and Forge, up to four Forges; two are enough to earn the levels research needs, and none
    # is built once the research is done. A Forge also earns money, so it only goes when its plot is wanted.
    G=c.faction('Gondor');condition(G,'g_PredBuild - Build Economy Building - Forge',('COUNTER','nx_HallDone',NE,1),own(LT,2,'GondorForge'))
    farm=need(G,'g_PredBuild - Build Economy Building - Farm');free=('CAN_BUILD_AT_BASE',ME,S.SITE)
    for i,w in enumerate((done,own(GE,2,'GondorForge'))):farm.kids.insert(1+i,e.C('OrCondition',1,b'',leafs(G,'Condition',[w,free])))
    few=lambda b,n:own(LT,n,b)
    R=lambda *a,**k:S.rotate(c,*a,**k)
    if c.has('good_plans'):
        riders,foot=('COUNTER','nx_Plan',EQ,1),('COUNTER','nx_Plan',EQ,2)
        R('Gondor','ForgeToStable','GondorForge','GondorStable',800,[[done,riders,few('GondorStable',2)]])
        R('Gondor','ForgeToBarracks','GondorForge','GondorBarracks',300,[[done,foot,few('GondorBarracks',2)]])
        R('Rohan','ArmoryToStable','RohanArmory','RohanStable',650,[[done,riders]],full=False)
        R('Rohan','ArmoryToRange','RohanArmory','RohanArcherRange',300,[[done,foot]],full=False)
    else:
        R('Gondor','ForgeToRange','GondorForge','GondorArcherRange',300,[[done,few('GondorArcherRange',2)]])
        R('Rohan','ArmoryToStable','RohanArmory','RohanStable',650,[[done]],full=False)
    R('Gondor','ForgeToMarket','GondorForge','GondorMarketPlace',1750,[[done,few('GondorMarketPlace',1)]])
    if isengard:R('Isengard','ArmoryTo'+isengard,'IsengardArmory',isengard,350,[[done]],full=False)
    if not moot:return
    # An economy plot of Rohan's can hold a farm or an Ent Moot; the other factions' plots hold nothing but economy. A plot farm stands
    # on a flag, not on a building plot, so it cannot be sold through swap_buildings: it is demolished and the sale price (half of 350) paid.
    # An empty flag goes to whoever stands next to it (in two test games to Isengard within a minute), so a peasant battalion walks to
    # the farm first. The 5,000 for the Moot is EA's own gift to its team for this (be_Econ_Secure_EntMoot); that team only looks for
    # plots nobody holds, at tech 3, and there are none by then.
    e._signatures().setdefault(('ScriptAction','NAMED_KILL'),(2,75,[(14,'s')],b''))
    M=c.faction('Rohan');farm='RohanFarmMultiplayer';ref='SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER';unpack=('CALL_SUBROUTINE','b_Econ_Try_Unpacking_LumberMills')
    ts=M.teams();src=[d for d in ts if d['teamName'][1]=='Economy - Expansion Ent Moot']
    if len(src)!=1:raise ValueError('Ent Moot team not found')
    M.set_teams(ts+[{**src[0],'teamName':(3,'NX Moot Builders'),'teamProductionCondition':(3,'NX BC - Moot Builders'),'teamOnCreateScript':(3,'NX Moot - Go'),'teamProductionPriority':(1,125)}])
    M.add(M.make('NX Moot - Clock',ALWAYS,[('SET_COUNTER','nx_Moot',0),('SET_MILLISECOND_TIMER','nx_MootDue',60.0*moot)],oneshot=True,hard_only=True),
          M.make('NX BC - Moot Builders',[ON+[('TIMER_EXPIRED','nx_MootDue'),('COUNTER','nx_Moot',EQ,0),('COUNTER','AI_Tech_Level',GE,2),own(EQ,0,'EntMoot'),own(GE,plots,farm),*S.CALM]],[('NO_OP',)],sub=True),
          M.make('NX Moot - Go',ALWAYS,[('SET_COUNTER','nx_Moot',1),('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',T,'NX Moot - Swap')],sub=True),
          M.make('NX Moot - Swap',ALWAYS,[('TEAM_MOVE_TO_NEAREST_OBJECT_OF_TYPE_OWNED_BY_PLAYER',T,farm,ME),('TEAM_GUARD_FOR_FRAMECOUNT',T,5),(ref,farm,ME,T,'NX_SELL'),('NAMED_KILL','NX_SELL'),
                 ('PLAYER_GIVE_MONEY',ME,175),('INCREMENT_COUNTER',1,'nx_Sold_FarmForMoot'),('SET_COUNTER','nx_Moot',2),
                 *[x for _ in range(8) for x in(('TEAM_GUARD_FOR_SECONDS',T,2),('CALL_SUBROUTINE','NX Moot - Unpack'))],('TEAM_GUARD_FOR_SECONDS',T,30),('TEAM_STOP_AND_DISBAND',T)],sub=True),
          M.make('NX Moot - Unpack',[[('COUNTER','nx_Moot',EQ,2),('NAMED_BASE_UNPACKABLE_FOR_PLAYER',f'ECON_FLAG_{i}',ME)] for i in range(1,17)],[('SET_COUNTER','nx_Moot',3),('PLAYER_GIVE_MONEY',ME,5000),unpack],sub=True),
          M.make('NX Moot - Up',[[('COUNTER','nx_Moot',EQ,3),own(GE,1,'EntMoot')]],[('SET_COUNTER','nx_Moot',4),('INCREMENT_COUNTER',1,'nx_Built_FarmForMoot')],every=5,hard_only=True))

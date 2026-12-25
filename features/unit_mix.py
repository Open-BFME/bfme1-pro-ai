from core import *
DOC='unit mix: Gondor Knights, Rohan Rohirrim, Isengard crossbows and (against stables) pikes, Mordor trolls first, then Haradrim and Mumakil'
ORDER=141
NEEDS=('openings','spend')          # Gondor only has a Stable at tech 1 with the fixed opening; saving goes through spend's team threshold
def bc(c,name,money,*more):
    """A team production condition: enough money for the unit, plus `more`. The engine itself checks the factory."""
    A=c.lib('ai_attack_execution')
    A.add(A.make(name,[ON+[('FLAG','AI_Attack_On',1),('COUNTER','g_Economy_Current_Money',GE,money),*more]],[('NO_OP',)],sub=True))
    return name
def tune(c,f,name,cond=None,prio=None,most=None,libs=1):
    n=0
    for m in(c.faction(f),c.SK[f]):
        ts=m.teams()
        for d in ts:
            if d['teamName'][1]!=name:continue
            n+=1
            if cond:d['teamProductionCondition']=(3,cond)
            if prio:d['teamProductionPriority']=(1,prio)
            if most:d['teamMaxInstances']=(1,most)
        m.set_teams(ts)
    if n!=libs:raise ValueError(f'{f} team {name}: found {n}, expected {libs}')
def own_less(n,what):return ('PLAYER_HAS_OBJECT_COMPARISON',ME,LT,n,what)
def save(c,f,extra,unit,n,factory):
    """While the faction has fewer than n of `unit`, every cheaper team waits until the unit is affordable too
    (the AI has no other way to save: the cheapest team that fits is built every 5 seconds)."""
    m=c.faction(f)
    m.add(m.make(f'NX - Save For {unit}',[ON+[('SKIRMISH_PLAYER_FACTION',ME,f),own_less(n,unit),('PLAYER_HAS_OBJECT_COMPARISON',ME,GE,1,factory)]],
                 [('SET_COUNTER','nx_Save',extra)],els=[('SET_COUNTER','nx_Save',0)],every=5,hard_only=True))
def apply(c,gondor=1,rohan=1,isengard=1,mordor=1,knights=4,rohirrim=4,crossbows=5,pikes=4,trolls=4,haradrim=8,mumakil=2,econ1=3,econ2=4):
    if gondor:
        tune(c,'Gondor','Attack - Cavalry Team Base',bc(c,'NX BC - Knights',800),70,knights)
        tune(c,'Gondor','Attack - Infantry Team Base',most=2)
        save(c,'Gondor',450,'GondorKnightHorde',knights,'GondorStable')
    if rohan:
        tune(c,'Rohan','Attack - Cavalry Team Base',bc(c,'NX BC - Rohirrim',600),75,rohirrim)
        for t in('Attack - Basic Team Base','Attack - Peasant Team Base'):tune(c,'Rohan',t,most=2)
        save(c,'Rohan',200,'RohanRohirrimHorde',rohirrim,'RohanStable')
    if isengard:
        # Uruk fighters take 40 command points a battalion, crossbows and pikes 30, and the Isengard AI ends at the cap with money to spare
        tune(c,'Isengard','Attack - Archery Team Base',bc(c,'NX BC - Crossbows',400),65,crossbows)
        tune(c,'Isengard','Attack - Pikemen Team Base',bc(c,'NX BC - Pikes',300,('COUNTER','g_PredBuild_Cavalry_Building_Count',GE,1)),65,pikes)
        tune(c,'Isengard','Attack - Basic Team',most=4)
    if not mordor:return
    # Orcs are free, but in the first test game Haradrim, upgrades and towers took every coin and no troll was bought. So while
    # Mordor owns fewer than `trolls`, everything that costs money waits for 1,200 (the Troll Cage, then a troll). Caps go by
    # owned objects, because teams merge into the hunt team and stop counting as instances.
    save(c,'Mordor',750,'MordorMountainTroll',trolls,'MordorOrcPit')
    T=bc(c,'NX BC - Trolls',1200,own_less(trolls,'MordorMountainTroll'))
    tune(c,'Mordor','Attack - Troll Team 1',T,90,2);tune(c,'Mordor','Attack - Troll Team 2',T,90,2)
    tune(c,'Mordor','Attack - Mumakil - Haradrim Team',bc(c,'NX BC - Mumakil',1500,own_less(mumakil,'MordorMumakil')),90,2)
    tune(c,'Mordor','Attack - Haradrim Team Base',bc(c,'NX BC - Haradrim',500,own_less(haradrim,'MordorHaradrimHorde'),('PLAYER_HAS_OBJECT_COMPARISON',ME,GE,trolls,'MordorMountainTroll')),70,4,libs=2)
    M=c.faction('Mordor')                  # the Orc Rush opening has no Troll Cage or Haradrim Palace before tech 2
    # A Mordor base has 8 plots. With `economy` it fills them with 3 Orc Pits and 5 Slaughterhouses by 3 minutes and the cage
    # waited 12 minutes for a building to die; orcs are free, so Mordor keeps the stock cap until tech 3.
    cap={'g_PREDBUILD_MAX_ECON':econ1,'g_PREDBUILD_MAX_ECON_TECHLVL1':econ1,'g_PREDBUILD_MAX_ECON_TECHLVL2':econ2};hit=[]
    def lower(n,ps):
        if n=='SET_COUNTER' and ps[0] in cap:hit.append(ps[0]);return (n,ps[0],cap[ps[0]])
    edit_actions(c.SK['Mordor'],lower,only={'g_Init - Initialize Predictive Building Values'})
    if sorted(hit)!=sorted(cap):raise ValueError(hit)
    # one shot each: a building under construction is not counted as owned, and a repeating script placed two cages
    site=('CAN_BUILD_AT_BASE',ME,'AI_CURRENT_CONSTRUCTION_SITE');rich=ON+[('SKIRMISH_PLAYER_FACTION',ME,'Mordor'),('COUNTER','g_Economy_Current_Money',GE,1200),site]
    M.add(M.make('NX - Build MordorTrollCage',[rich+[('PLAYER_HAS_OBJECT_COMPARISON',ME,GE,2,'MordorOrcPit'),('PLAYER_HAS_OBJECT_COMPARISON',ME,EQ,0,'MordorTrollCage')]],
                 [('BUILD_BASE_BUILDING','MordorTrollCage','AI_CURRENT_CONSTRUCTION_SITE','AI_STABLE_EXTRA')],every=5,oneshot=True,hard_only=True),
          M.make('NX - Build MordorHaradrimPalace',[rich+[('PLAYER_HAS_OBJECT_COMPARISON',ME,GE,trolls,'MordorMountainTroll'),('PLAYER_HAS_OBJECT_COMPARISON',ME,EQ,0,'MordorHaradrimPalace')]],
                 [('BUILD_BASE_BUILDING','MordorHaradrimPalace','AI_CURRENT_CONSTRUCTION_SITE','AI_ARCHERY_RANGE_EXTRA')],every=5,oneshot=True,hard_only=True))

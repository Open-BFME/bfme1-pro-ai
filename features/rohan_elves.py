from core import *
from build import feature
DOC='Rohan against Mordor has half the command points (230 to 460 in 1v1) and trolls to kill: from second `start` on it fills them with Elves and a few Rohirrim instead of peasants and Yeomen, researches fire arrows first, keeps its stable and puts farms where it needs no second factory'
ORDER=158                                 # after every feature that changes teams or their conditions
NEEDS=('combos','good_plans','good_heroes','sell_finished')
CHEAP={'RohanPeasantHorde','RohanArcherHorde','RohanRohirrimHorde','RohanRohirrimArcherHorde'}      # riders beat Uruks and orcs, but are the worst buy for their points against trolls and pikes
ERRANDS=('NX Raid Riders','Economy','NX Post','NX Moot','Defense')      # single battalions that raid, build, claim or guard
MORDOR=('PLAYER_HAS_OBJECT_COMPARISON',EN,GE,1,'MordorOrcPit')          # against Isengard, who is richer and has no trolls, the same change lost as often as it helped
RANGE,YEOMEN='RohanArcherRange','RohanArcherHorde'
def apply(c,start=360,elves=9,rohirrim=2):
    A=c.lib('ai_attack_execution');R=c.faction('Rohan');D=c.lib('ai_desires');U=c.lib('ai_upgrade_execution');here=ON+[('SKIRMISH_PLAYER_FACTION',ME,'Rohan')]
    on,off=('COUNTER','nx_Elves',EQ,1),('COUNTER','nx_Elves',EQ,0);is_=lambda x,v:('COUNTER',f'nx_Elves{x}',EQ,v)
    own=lambda cmp,n,what:('PLAYER_HAS_OBJECT_COMPARISON',ME,cmp,n,what);money=lambda n:('COUNTER','g_Economy_Current_Money',GE,n);hero=('COUNTER_COUNTER','g_Economy_Current_Money',GE,'nx_HeroSave')
    flag=lambda name,x,when:D.make(f'NX Elves - {name}',[here+when],[('SET_COUNTER',x,1)],els=[('SET_COUNTER',x,0)],every=5,hard_only=True)
    D.add(D.make('NX Elves - Clock',ALWAYS,[('SET_COUNTER',f'nx_Elves{x}',0) for x in('','Range','Arrows')]+[('SET_MILLISECOND_TIMER','nx_ElvesFrom',float(start))],oneshot=True),
          flag('On','nx_Elves',[('TIMER_EXPIRED','nx_ElvesFrom'),MORDOR,own(GE,1,RANGE)]),flag('Range Ready','nx_ElvesRange',[('PLAYER_HAS_OBJECT_OF_VETERANCY',ME,RANGE,GE,2)]))
    # What is trained from then on. Elves need a range of level 2, which three battalions of Yeomen give it
    best={'Attack - Cavalry Team Base':('RohanRohirrimHorde',600,rohirrim,88,[]),'Attack - Archery Team 4a':('RohanElvenWarriorHorde',600,elves,88,[]),'Attack - Archery Team Base':(YEOMEN,250,3,87,[is_('Range',0)])};n=0
    for m in(R,c.SK['Rohan']):
        ts=m.teams()
        for d in ts:
            name=d['teamName'][1];cond=d.get('teamProductionCondition',(3,''))[1];units={d[f'teamUnitType{i}'][1] for i in range(1,8) if d.get(f'teamUnitMaxCount{i}',(1,0))[1]}-{'<none>',''}
            if not cond or not units or name.startswith(ERRANDS) or not(units<=CHEAP or name in best):continue
            src=next(l for l in(c.SK['Rohan'],R,A,*c.M.values()) if l.find(cond));new=f'NX Elves BC - {name}'
            before=[[(q[0],*q[1]) for q in(read(src,k) for k in g.kids)]+[off] for g in groups(src.find(cond))]
            if name in best:
                unit,price,most,prio,more=best.pop(name);before=before*(name=='Attack - Cavalry Team Base')+[ON+[('FLAG','AI_Attack_On',1),on,money(price),hero,own(LT,most,unit),*more]]
                for i in range(1,8):
                    if f'teamUnitType{i}' in d:d[f'teamUnitType{i}']=(3,'<none>');d[f'teamUnitMinCount{i}']=d[f'teamUnitMaxCount{i}']=(1,0)
                d.update(teamUnitType1=(3,unit),teamUnitMinCount1=(1,1),teamUnitMaxCount1=(1,1),teamProductionPriority=(1,prio),teamMaxInstances=(1,most))
            A.add(A.make(new,before,[('NO_OP',)],sub=True));d['teamProductionCondition']=(3,new);n+=1
        m.set_teams(ts)
    if best or n<13:raise ValueError(f'Rohan teams changed: {n} found, without {list(best)}')
    # Fire arrows first: with them five battalions of Elves beat four trolls and lose nobody, without them they lose the fight
    need(U,'NX Sell - Rohan FireArrows Done').kids+=leafs(U,'ScriptAction',[('SET_COUNTER','nx_ElvesArrows',1)])
    for t,_ in feature('upgrades').TECH['Rohan']:
        if t!='FireArrows':
            for g in groups(need(U,f'NX - Research Rohan {t}')):g.kids.append(U._leaf('Condition',('COUNTER_COUNTER','nx_ElvesArrows',GE,'nx_Elves')))
    s=need(U,'NX - Research Rohan FireArrows');g=[(q[0],*q[1]) for q in(read(U,k) for k in groups(s)[0].kids)];k=[i for i,q in enumerate(g) if q[:3]==('COUNTER','g_Economy_Current_Money',GE)]
    if len(k)!=1:raise ValueError('upgrades changed')
    s.kids.insert(1,e.C('OrCondition',1,b'',leafs(U,'Condition',g[:k[0]]+[money(1300),on]+g[k[0]+1:])))
    # Treebeard (2,500) was bought in minute 5, for the price of fire arrows and heavy armour
    ts=R.teams();d=next(d for d in ts if d['teamName'][1]=='Attack - Ent Team TreeBeard')
    A.add(A.make('NX Elves BC - Treebeard',[ON+[('FLAG','AI_Attack_On',1),hero,('COUNTER','nx_Hero',EQ,0),on,own(GE,3,'RohanElvenWarriorHorde'),is_('Arrows',1)],ON+[('FLAG','AI_Attack_On',1),hero,off,('PLAYER_HAS_OBJECT_COMPARISON',EN,EQ,0,'MordorOrcPit')]],[('NO_OP',)],sub=True))
    d['teamProductionCondition']=(3,'NX Elves BC - Treebeard');R.set_teams(ts)
    # `good_plans` sold the only stable at the sight of the fourth troll, and nothing with a horse was seen again
    to=need(D,'NX Plan - To Foot');mine=[g for g in groups(to) if any(read(D,k)[1][-1:]==['Rohan'] for k in g.kids)]
    if len(mine)!=1:raise ValueError('good_plans changed')
    mine[0].kids.append(D._leaf('Condition',('PLAYER_HAS_OBJECT_COMPARISON',EN,EQ,0,'MordorOrcPit')))
    for name in('a_BB - Stables 2','a_BB - Stables 3','NX Swap ArmoryToStable - Sell'):
        for g in groups(need(R,name)):g.kids.append(R._leaf('Condition',off))
    feature('swap_buildings').rotate(c,'Rohan','ArmoryToFarm','RohanArmory','RohanFarm',350,[[('COUNTER','nx_HallDone',EQ,1),on]],full=False)

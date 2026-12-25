from core import *
from build import feature
DOC='Knights, Rohirrim, horse archers and Haradrim take the wedge when they leave their building and keep it (EA: wedge without an enemy, line in the fight); Mordor trains some Easterling pikes against cavalry, which walk in line and form the block when enemies are near'
ORDER=170                                 # after every feature that adds teams or hooks
NEEDS=('raids','heroes_with_army','mordor')
WEDGE={'Rohan':{'RohanRohirrimHorde':'Rohirrim','RohanRohirrimArcherHorde':'RohirrimArcher'},'Gondor':{'GondorKnightHorde':'Knight','RohanRohirrimHorde_Summoned':'Rohirrim'},'Mordor':{'MordorHaradrimHorde':'Haradrim'}}
STOCK={'Rohan':('Rohirrim','Rohirrim Archer'),'Gondor':('Knights','Rohirrim'),'Mordor':('Haradrim','Soldiers of Rhun')}
PIKES='MordorEasterlingHorde'
# The button is a toggle, and no condition can tell which formation a battalion is in: the object keeps its name. So the
# battalion itself is marked with an object status that nothing in this game uses, and keeps the mark in every team it joins.
# The button sends a command to the network from every machine, so with two human players it is pressed twice and does nothing
# (EA's scripts have the same limit). The engine obeys it at the start of the next frame.
WEDGED,BLOCKED='RIDER7','RIDER8'
PLAIN={'RohanPeasantHorde','GondorFighterHorde','MordorFighterHorde','MordorMumakil','RohanTheoden','RohanEomer'}      # may stand beside them in a new team: no second formation, or none that matters here
def apply(c,easterlings=3,near=300.0):
    press=lambda k:('TEAM_USE_COMMANDBUTTON_ABILITY',T,f'Command_ToggleFormation{k}')
    some=lambda s:('TEAM_SOME_HAVE_OBJECT_STATUS',T,s);mark=lambda s,v:('TEAM_CHANGE_OBJECT_STATUS',T,s,v);go=lambda v:('SET_FLAG','nx_FormGo',v)
    F=c.lib('lib_formation_behaviors')
    # Four hooks that run one after the other in the same frame, because a script on a team can only be told what is true, not what is not.
    # A battalion that is still walking out of its building cannot change formation.
    F.add(F.make('NX Wedge 1',[[('TEAM_HAS_UNITS',T)]],[go(1)],sub=True),
          F.make('NX Wedge 2',[[some('UNSELECTABLE')],[some(WEDGED)]],[go(0)],sub=True),
          *[F.make(f'NX Wedge 3 {k}',[[('FLAG','nx_FormGo',1)]],[go(0),press(k),mark(WEDGED,1),('INCREMENT_COUNTER',1,'nx_Wedges')],sub=True) for k in sorted({k for u in WEDGE.values() for k in u.values()})])
    up,down=('TEAM_THREAT_LEVEL',T,GE,5.0,near),('TEAM_THREAT_LEVEL',T,LE,0.0,near+50)
    F.add(F.make('NX Block 1',[[up]],[go(1)],sub=True),
          F.make('NX Block 2',[[some('UNSELECTABLE')],[some(BLOCKED)]],[go(0)],sub=True),
          F.make('NX Block 3',[[('FLAG','nx_FormGo',1)]],[go(0),press('Easterling'),mark(BLOCKED,1),('INCREMENT_COUNTER',1,'nx_Blocks')],sub=True),
          F.make('NX Block 4',[[down,('TEAM_ALL_HAS_OBJECT_STATUS',T,BLOCKED),('TEAM_HAS_UNITS',T)]],[press('Easterling'),mark(BLOCKED,0),('INCREMENT_COUNTER',1,'nx_Unblocks')],sub=True,every=3))
    if easterlings:
        P=feature('evil_plans')
        # Each battalion stays a team of its own beside the army, as the Witch-king does: in the attack team the button would also turn the Haradrim.
        t='Attack - Soldier Team Base';m=c.faction('Mordor');drop=[h for h in e.hooks(next(d for d in m.teams() if d['teamName'][1]==t)) if h.startswith(('b_AIAttack','b_Defense','b_Attack'))]
        P.rehook(c,'Mordor',t,drop,[f'NX Fly {k}' for k in(0,1,2,3)])
        P.tune(c,'Mordor',t,P.bc(c,'NX Ev BC - Easterlings',[P.plan(2),P.AFFORD,P.own(LT,easterlings,PIKES)]),71,easterlings,teamIsAIRecruitable=(0,0))
    for f,kinds in WEDGE.items():
        old={f'b_Formation - {s} - {w}' for s in STOCK[f] for w in('Init Formation','Normal','Wedge','Porcupine')};n=0
        libs=[c.faction(f),c.SK[f]]+([c.lib('ai_attack_execution')] if f=='Gondor' else [])
        for m in libs:
            ts=m.teams()
            for d in ts:
                slots=[f'teamGenericScriptHook{i}' for i in range(32)]
                h=[x for x in(d.get(s,(3,''))[1] for s in slots) if x];units=[d[f'teamUnitType{i}'][1] for i in range(1,8) if d.get(f'teamUnitType{i}',(3,'<none>'))[1] not in('','<none>') and d[f'teamUnitMaxCount{i}'][1]]
                new=[x for x in h if x not in old];mine=[u for u in units if u in kinds]
                if mine and d['teamName'][1]!='Defense - AntiArtillery Close':
                    odd=set(units)-set(kinds)-PLAIN-{PIKES}
                    if odd:raise ValueError(f"{f} {d['teamName'][1]}: {odd}")
                    # one battalion a team: a second one that joins later would be taken for formed
                    for i in range(1,8):
                        if d.get(f'teamUnitType{i}',(3,''))[1] in kinds and d[f'teamUnitMaxCount{i}'][1]>1:
                            if len(units)==1:d['teamMaxInstances']=(1,d['teamMaxInstances'][1]*d[f'teamUnitMaxCount{i}'][1])
                            d[f'teamUnitMaxCount{i}']=(1,1);d[f'teamUnitMinCount{i}']=(1,min(1,d[f'teamUnitMinCount{i}'][1]))
                    if PIKES not in units:new+=['NX Wedge 1','NX Wedge 2',f'NX Wedge 3 {kinds[mine[0]]}'];n+=1
                if easterlings and d['teamName'][1]=='Attack - Soldier Team Base':new+=[f'NX Block {i}' for i in(1,2,3,4)]
                if len(new)>32:raise ValueError(f"{d['teamName'][1]}: {len(new)} hooks")
                for s in slots:d.pop(s,None)
                for s,x in zip(slots,new):d[s]=(3,x)
            m.set_teams(ts)
        if not n:raise ValueError(f)
        c.say(f,'teams that form the wedge:',n)

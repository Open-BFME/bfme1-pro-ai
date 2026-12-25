from core import *
from build import feature
DOC='two Drummer Trolls beside two mountain trolls, a third beside five; they walk with the trolls and never fight, because fighting switches their leadership off'
ORDER=174
NEEDS=('mordor',)
DRUM,TROLL,TEAM='MordorDrummerTroll','MordorMountainTroll','Attack - Drummer Troll'
def apply(c,second=2,third=5,every=3):
    P=feature('evil_plans');own=P.own;m=c.faction('Mordor');MOVE='TEAM_MOVE_TO_NEAREST_OBJECT_OF_TYPE_OWNED_BY_PLAYER'
    want=[P.money(1300),('COUNTER','nx_EvKing',EQ,0)]
    P.tune(c,'Mordor',TEAM,P.bc(c,'NX BC - Drummers',want+[own(LT,2,DRUM),own(GE,second,TROLL)],want+[own(LT,3,DRUM),own(GE,third,TROLL)]),96,3,teamOnCreateScript=(3,'NX Drums New'),teamIsAIRecruitable=(0,0))
    ts=m.teams();next(d for d in ts if d['teamName'][1]==TEAM).update({f'teamGenericScriptHook{i}':(3,x) for i,x in enumerate(('NX Drums Follow','NX Drums Home'))});m.set_teams(ts)
    # No roar: trolls walk 75 a second and drummers 44, so in five games a drummer was within 150 in 4 of 97 moments in which a troll ran at an enemy.
    # the band is counted without them now
    for n in('NX Trolls Full','NX Trolls Nearly'):
        s=need(m,n);(name,p),=[read(m,k) for k in groups(s)[0].kids]
        if name!='TEAM_HAS_FEWER_THAN_X_UNITS_WITH_KINDOF':raise ValueError(n)
        groups(s)[0].kids[0]=m._leaf('Condition',(name,p[0],p[1]-1,p[2]))
    m.add(m.make('NX Drums New',ALWAYS,[('TEAM_SET_ATTITUDE',T,-3),('TEAM_CHANGE_OBJECT_STATUS',T,'HUNT_WHEN_IDLE',0),('INCREMENT_COUNTER',1,'nx_Drummers')],sub=True),
          m.make('NX Drums Follow',[[own(GE,1,TROLL)]],[(MOVE,T,TROLL,ME)],sub=True,every=every),
          m.make('NX Drums Home',[[own(EQ,0,TROLL)]],[(MOVE,T,'BaseDefenseNode5',ME)],sub=True,every=10))

from core import *
from build import feature
DOC='Isengard and Mordor with money left at the command point limit: a Siege Works in place of a farm building, ballistae or catapults, Berserkers (4 command points each) and more trolls; worn battalions and spare orcs go into the slaughterhouse to make room'
ORDER=151                                 # after isengard, mordor and raids
NEEDS=('isengard','mordor','swap_buildings','combos')
FEED='NX Feed'
def apply(c,rich=4000,siege=4,berserkers=24,trolls=14,room=15,worn=45,orcs=9):
    P=feature('evil_plans');S=feature('swap_buildings');also=feature('warg_pack').also;own,money,here=P.own,P.money,P.here
    points=lambda cmp,n:('COUNTER','g_Attack_Command_Point_Available',cmp,n)
    def works(f,old,new,when):             # on a free plot, or on that of a farm building; one timer, so only one of the two puts it up
        t=f'nx_EvWait{new}';when=[*when,own(EQ,0,new)];P.place(c,f,new,1500,when,wait=120.0)
        S.rotate(c,f,f'{old}To{new}',old,new,1500,[[*when,('TIMER_EXPIRED',t)]],keep=2,also=[('SET_MILLISECOND_TIMER',t,120.0)])
    # --- Isengard. Everything but heroes, Berserkers (4) and ballistae (15) costs 30 to 40 command points
    I=c.faction('Isengard');F='Isengard'
    works(F,'Furnace','IsengardSiegeWorks',[money(rich),own(GE,1,'IsengardLurtz')])
    S.rotate(c,F,'FurnaceToUrukPit','Furnace','IsengardUrukPit',300,[[money(2*rich),own(LT,4,'IsengardUrukPit'),own(GE,1,'IsengardSiegeWorks')]],keep=2)
    P.tune(c,F,'Attack - Berserker Team',P.bc(c,'NX Late BC - Berserkers',[money(2500),own(LT,6,'IsengardBeserker')],[money(rich),own(LT,berserkers,'IsengardBeserker')]),85,20)
    P.tune(c,F,'Attack - Artillery Team Base',P.bc(c,'NX Late BC - Ballistae',[money(2500),own(LT,siege,'IsengardBallista')]),90,siege,teamUnitMinCount2=(1,0),teamUnitMaxCount2=(1,0))
    # --- Mordor. While it saves for the Witch-king (nx_EvKing) nothing else may take the money
    M=c.faction('Mordor');F='Mordor';free=[('COUNTER','nx_EvKing',EQ,0),money(rich)]
    works(F,'SlaughterHouse','MordorSiegeWorks',[*free,own(GE,1,'MordorTrollCage')])
    P.tune(c,F,'Attack - Artillery Team Base',P.bc(c,'NX Late BC - Catapults',[money(2500),('COUNTER','nx_EvKing',EQ,0),own(LT,siege,'MordorCatapult')]),90,siege)
    A=c.lib('ai_attack_execution');also(A,'NX Ev BC - Trolls',ON+[('FLAG','AI_Attack_On',1),*free,own(LT,trolls,'MordorMountainTroll')])
    g=[g for g in groups(need(A,'NX Ev BC - Orcs')) if any(read(A,k)[1][-1:]==['MordorMountainTroll'] for k in g.kids)]
    if len(g)!=1:raise ValueError('NX Ev BC - Orcs changed')
    g[0].kids.append(A._leaf('Condition',('COUNTER','g_Economy_Current_Money',LT,rich)))      # orcs are free and would take every point a troll needs
    # --- room: one battalion that is not in a fight, every 15 s. Combined battalions, Berserkers and riders are not let in.
    e._signatures().setdefault(('ScriptAction','TEAM_ENTER_NAMED'),(2,54,[(3,'s'),(14,'s')],b''))      # template 54 in script_engine.cpp
    X=c.M['ai_initialize'];ts=X.teams();X.set_teams(ts+[{**next(d for d in ts if d['teamName'][1]=='AI Sequencer'),'teamName':(3,FEED)}])
    for f,m,limit,teams,kinds,when in(('Isengard',I,worn,('NX Combined','Attack - Basic Team','AI Attack Hunt Team'),('IsengardFighterHorde','IsengardUrukCrossbowHorde','IsengardPikemanHorde'),[money(rich)]),
                                      ('Mordor',M,100,('NX Combined','Attack - Base Team Defender','Attack - Base Team','Attack - Infantry Team 1'),('MordorFighterHorde','MordorArcherHorde'),
                                       [('COUNTER','nx_EvKing',EQ,0),money(1200),own(LT,trolls,'MordorMountainTroll'),own(GE,1,'MordorTrollCage'),('COUNTER','nx_EvHorde',GE,orcs)])):
        have={d['teamName'][1] for d in m.teams()}
        if not have.issuperset(teams):raise ValueError((f,set(teams)-have))
        N=lambda x:f'NX Feed {x} {f}';call=lambda x:('CALL_SUBROUTINE',N(x));sub=lambda x,w,do,els=():m.add(m.make(N(x),[w],do,els=els,sub=True))
        m.add(m.make(N('Lists'),ALWAYS,[('OBJECTLIST_ADDOBJECTTYPE','NX Feed Kinds',k) for k in kinds]+[('OBJECTLIST_ADDOBJECTTYPE','NX Feed Doors',k) for k in('SlaughterHouse',f'{f}CastleBaseKeep',f'{f}CampKeep')],oneshot=True),
              m.make(N('Watch'),[here(f)+[points(LT,room),*when,*S.CALM]],[('SET_COUNTER','nx_FeedGo',1)]+[call(f'Take {i}') for i in range(len(teams))],every=15,hard_only=True))
        for i,t in enumerate(teams):           # health is only known for a team, so one battalion is taken out and judged alone
            sub(f'Take {i}',[('COUNTER','nx_FeedGo',EQ,1)],[('TEAM_RECRUIT_UNITS_FROM_TEAM',FEED,1,'NX Feed Kinds',t),call('Judge'),call(f'Back {i}')])
            sub(f'Back {i}',[('COUNTER','nx_FeedGo',EQ,1)],[('TEAM_MERGE_INTO_TEAM',FEED,t)])
        sub('Judge',[('EVAL_TEAM_HEALTH',FEED,LE,limit),('EVAL_TEAM_HEALTH',FEED,GT,0),('TEAM_THREAT_LEVEL',FEED,LT,1.0,400.0),('TEAM_HAS_UNITS',FEED)],
            [('SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER','NX Feed Doors',ME,FEED,'NX_FEED_DOOR'),('TEAM_CHANGE_OBJECT_STATUS',FEED,'HUNT_WHEN_IDLE',0),('TEAM_ENTER_NAMED',FEED,'NX_FEED_DOOR'),('SET_COUNTER','nx_FeedGo',0),('INCREMENT_COUNTER',1,'nx_Fed')])

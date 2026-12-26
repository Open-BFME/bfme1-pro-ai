from core import *
DOC='openings that work without gifted money: one building after another, each as soon as it can be paid, then farms up to the count top players have (the stock scripts order everything at once and lose what they cannot pay)'
ORDER=149                                 # after openings
NEEDS=('openings','spend')
SCRIPT={'Gondor':'Cavalry','Rohan':'Cavalry','Isengard':'Uruks','Mordor':'Orc Rush '};SITE='AI_CURRENT_CONSTRUCTION_SITE'
FARM,FRONT=(1,'Center1','AI_FARM_LAST_BUILT'),(0,'CastleFront','AI_STATUE');HALL=lambda name:(0,'Center1',name)
LISTS={'Gondor':[('GondorFarm',350,FARM),('GondorForge',400,FARM),('GondorStable',800,(0,'CastleFront','AI_STABLE_1')),('GondorHeroStatue',250,FRONT),('GondorWell',250,(0,'CastleFront','AI_WELL')),('GondorFarm',350,FARM)],
       'Rohan':[('RohanFarm',350,FARM),('RohanFarm',350,FARM),('RohanStable',650,(0,'Flank1','AI_STABLE_1')),('RohanHeroStatue',250,FRONT),('RohanWell',250,(0,'CastleFront','AI_WELL')),('RohanFarm',350,FARM)],
       'Isengard':[('IsengardUrukPit',300,HALL('AI_BARRACKS_1')),('Furnace',350,FARM),('Furnace',350,FARM),('IsengardUrukPit',300,HALL('AI_BARRACKS_2')),('Furnace',350,FARM)],
       'Mordor':[('MordorOrcPit',400,HALL('AI_BARRACKS_7')),('SlaughterHouse',350,FARM),('MordorOrcPit',400,HALL('AI_BARRACKS_1')),('SlaughterHouse',350,FARM),('SlaughterHouse',350,FARM)]}
FARMS={'Gondor':(('GondorFarm',350,3),('GondorForge',400,2)),'Rohan':(('RohanFarm',350,5),),'Isengard':(('Furnace',350,5),),'Mordor':(('SlaughterHouse',350,5),)}
def apply(c,wait=45,bank=400,second=800,third=1200):
    D=c.lib('ai_desires');s=need(D,'NX - Team Money');s.kids+=leafs(D,'ScriptAction',[('COUNTER_MATH_COUNTER','nx_TeamMoney',ADD,'nx_OpenSave')])
    for f,m in c.SK.items():
        s=need(m,f'a_Skirmish - Init Build - {SCRIPT[f]}');edit_actions(m,lambda n,p:() if n.startswith('BUILD_BASE') else None,only={s.label()})
        s.kids+=leafs(m,'ScriptAction',[('SET_COUNTER','nx_Open',1),('SET_MILLISECOND_TIMER','nx_OpenWait',float(wait))])
        for i,(what,price,(econ,spot,name)) in enumerate(LISTS[f],1):
            step=ON+[('COUNTER','nx_Open',EQ,i)]
            advance=[('INCREMENT_COUNTER',1,'nx_Open'),('SET_COUNTER','nx_OpenSave',0)]
            when=step+[('PLAYER_HAS_CREDITS',price,LE,ME),('CAN_BUILD_AT_BASE',ME,SITE)]
            order=[('BUILD_BASE_BUILDING_PER_TACTICAL_MARKER',what,econ,spot,SITE,name)]
            if c.has('well') and what==f+'Well':
                # An unfinished Well is not yet owned. Share the builder's cooldown and honour either home order, not a forward Well.
                orders=('nx_WellBuilt','nx_Built_FarmToWell')
                when+=[('COUNTER','nx_Swap',EQ,0)]+[('COUNTER',k,EQ,0) for k in orders]
                order+=[('SET_MILLISECOND_TIMER','nx_WellDue',45.0),('INCREMENT_COUNTER',1,'nx_WellBuilt')]
                m.add(m.make('NX Opening Well Ordered',[step+[('COUNTER',k,GT,0)] for k in orders],advance,hard_only=True))
                # The independent builder can fill the last plot before the statue or final farm is affordable.
                full=ON+[('COUNTER','nx_Open',GE,i-1),('COUNTER','nx_Open',LE,len(LISTS[f])),('COUNTER','nx_PlotFree',EQ,0)]
                m.add(m.make('NX Opening Well Full',[full+[('COUNTER',k,GT,0)] for k in orders],
                             [('SET_COUNTER','nx_Open',len(LISTS[f])+1),('SET_COUNTER','nx_OpenSave',0)],hard_only=True))
            m.add(m.make(f'NX Opening {i} {what}',[when],order+advance,every=1,hard_only=True))
            # soldiers wait for a dear building, but not before the first ones have left for the plots
            if price>400:m.add(m.make(f'NX Opening {i} Save',[ON+[('COUNTER','nx_Open',EQ,i),('TIMER_EXPIRED','nx_OpenWait'),('CAN_BUILD_AT_BASE',ME,SITE)]],[('SET_COUNTER','nx_OpenSave',price)],els=[('SET_COUNTER','nx_OpenSave',0)],every=2,hard_only=True))
        # The stock builder wants 1,200 and 2,000 in the bank from tech 2 and 3 on, which an honest AI never has: it would stop building for good.
        money={'g_PREDBUILD_MONEY_NEEDED_TECH_LVL2':second,'g_PREDBUILD_MONEY_NEEDED_TECH_LVL3':third}
        if edit_actions(m,lambda n,p:(n,p[0],money[p[0]]) if n=='SET_COUNTER' and p[0] in money else None,only={'g_Init - Initialize Predictive Building Values'})!=2:raise ValueError(f)
        for what,price,most in FARMS[f]:
            m.add(m.make(f'NX Opening Then {what}',[ON+[('COUNTER','nx_Open',GT,len(LISTS[f])),('PLAYER_HAS_CREDITS',max(price,bank),LE,ME),('PLAYER_HAS_OBJECT_COMPARISON',ME,LT,most,what),('CAN_BUILD_AT_BASE',ME,SITE),
                         ('UNIT_THREAT_LEVEL','AI_BASE',LT,10.0,900.0)]],[('BUILD_BASE_BUILDING_PER_TACTICAL_MARKER',what,*FARM[:2],SITE,FARM[2])],every=12,hard_only=True))

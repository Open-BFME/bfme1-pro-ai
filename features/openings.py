from core import *
DOC='one human-style opening per faction instead of a random personality'
ORDER=140
SITE='AI_CURRENT_CONSTRUCTION_SITE';B='BUILD_BASE_BUILDING_PER_TACTICAL_MARKER'
PICK={'Rohan':4,'Gondor':4,'Isengard':1,'Mordor':1}   # Rohan "Cavalry" and Mordor "Orc Rush" already match the human opening
def apply(c,skip=''):
    skip=skip.split('+') if skip else []
    if set(skip)-set(PICK):raise ValueError(skip)
    for f,m in c.SK.items():
        if f in skip:continue
        def fixed(n,p):
            if n=='SET_RANDOM_COUNTER' and p[0]=='g_Skirmish_Random_AI_Type':return ('SET_COUNTER',p[0],PICK[f])
        if edit_actions(m,fixed,only={'g_Init - Initialize Global AI Values'})!=1:raise ValueError(f)
    if 'Isengard' not in skip:
        m=c.SK['Isengard'];s=need(m,'a_Skirmish - Init Build - Uruks')      # Uruk Pit before the Furnaces
        b=[i for i,k in enumerate(s.kids) if k.name=='ScriptAction' and read(m,k)[0]==B]
        if len(b)!=3 or m.actions(s)[-1][1]!='IsengardUrukPit':raise ValueError('Isengard Uruks opening changed')
        s.kids.insert(b[0],s.kids.pop(b[2]))
    if 'Gondor' in skip:return
    m=c.SK['Gondor'];s=need(m,'a_Skirmish - Init Build - Cavalry')      # Farm, Forge, Stable, then Knights from the first wave
    s.kids=groups(s)+leafs(m,'ScriptAction',[('SET_COUNTER','g_PREDBUILD_MAX_CAVALRY',1),('SET_COUNTER','g_PREDBUILD_MAX_CAVALRY_TECH_LVL1',1),('SET_COUNTER','g_PREDBUILD_MAX_CAVALRY_TECH_LVL2',2),
        ('SET_COUNTER','g_PREDBUILD_MAX_ARCHERY',1),('SET_COUNTER','g_PREDBUILD_MAX_ARCHERY_TECH_LVL1',1),('SET_COUNTER','g_PREDBUILD_MAX_ARCHERY_TECH_LVL2',1),
        ('SET_COUNTER','g_PREDBUILD_MAX_INFANTRY',0),('SET_COUNTER','g_PREDBUILD_MAX_INFANTRY_TECH_LVL1',0),('SET_COUNTER','g_PREDBUILD_MAX_INFANTRY_TECH_LVL2',1),
        ('PLAYER_GIVE_MONEY',ME,750),(B,'GondorFarm',1,'Center1',SITE,'AI_FARM_LAST_BUILT'),(B,'GondorForge',1,'Center1',SITE,'AI_FORGE_LAST_BUILT'),(B,'GondorStable',0,'CastleFront',SITE,'AI_STABLE_1')])
    s=need(m,'a_BC - Wave 3 Cavalry');g=groups(s)[1];n=0
    for i,k in enumerate(g.kids):
        name,ps=read(m,k)
        if name=='COUNTER_COUNTER' and ps[2]=='g_ATTACK_BUILD_WAVE_3':g.kids[i]=m._leaf('Condition',(name,ps[0],ps[1],'g_ATTACK_BUILD_WAVE_1'));n+=1
    if n!=1:raise ValueError('Gondor cavalry wave condition changed')

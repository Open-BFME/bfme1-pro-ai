from core import *
from build import feature
import re
DOC='Gondor and Rohan take the free outpost nearest to them and their ally, on their own side of the map, and put a Well and a hero statue on it (both work on every ally\'s units); a marker tells allies, who leave that outpost to them and send their hurt teams to its Well'
ORDER=165                                 # after spend, sell_finished, raids and well, whose scripts it adds to
NEEDS=('target','spend','swap_buildings','summon','retreat')      # target leaves the markers NXTarget<n> that name the enemies
# An outpost costs 800, a Well and a statue 250 each; it has three building plots. In Patch 2.22 the statue gives +75% damage and no fear.
# A flag belongs to whoever stands next to it until its outpost is paid for. The stock AI pays for any flag its troops happen to stand at.
# nx_Post: number of the chosen flag (BASE_FLAG_<n>), 0 none. nx_PostStands, nx_PostWell, nx_PostStatue: what is there now.
FLAGS=range(1,17);PLAYERS=range(1,9);KEEP={'Gondor':'GondorOutpost','Rohan':'RohanOutpost'};STATUE={'Gondor':'GondorHeroStatue','Rohan':'RohanHeroStatue'};WELL={'Gondor':'GondorWell','Rohan':'RohanWell'}
NEAR='SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER';COPY='SET_UNIT_REFERENCE_TO_REFERENCE';MOVE='TEAM_MOVE_TO_NEAREST_OBJECT_OF_TYPE_OWNED_BY_PLAYER'
PIN,ALLY,ASK,OPEN,CREW='NX Post Pin','NX Post Ally Pin','NX Post Ask','NX Post Open','NX Post Builders'
sig=lambda k:(f'NXPost{k}','NX Post Signal')
def pins(c):
    """Invisible objects that stand on the chosen flag and on the ally's base: places that teams can be measured from and sent to."""
    O=c.lib('ai_opposition');ts=O.teams();like=next(d for d in ts if d['teamName'][1]=='Threat Finder - Center')
    like={k:v for k,v in like.items() if not k.startswith('teamGenericScriptHook')};c.markers|={'NXPostPin':'NX Post Signal','NXPostAllyPin':'NX Post Signal'}
    O.set_teams(ts+[{**like,'teamName':(3,t),'teamUnitType1':(3,o)} for t,o in((PIN,'NXPostPin'),(ALLY,'NXPostAllyPin'))])
def lists(c):
    L=c.lib('lib_object_lists');types=lambda l:{a[2] for s in L.scripts() for a in L.actions(s) if a[:2]==('OBJECTLIST_ADDOBJECTTYPE',l)}
    all_={'NX Post Flags':{'OutpostFlag','ExpansionFlag'},'NX Post Keeps':set(KEEP.values()),'NX Post Wells':set(WELL.values()),'NX Post Bases':types('Castle_Flags')|types('Camp_Flags')-{'ExpansionFlag'}}
    if len(all_['NX Post Bases'])<9:raise ValueError(all_)
    need(L,'g_Init - Hero Lists').kids+=[L._leaf('ScriptAction',('OBJECTLIST_ADDOBJECTTYPE',l,t)) for l,s in all_.items() for t in sorted(s)]
def choose(sub,step,steps):
    """Weigh the flag NX_POST_FLAG: distances are counted in steps, because scripts can only compare them. The best is nearest to both bases."""
    call=lambda *x:[('CALL_SUBROUTINE',f'NX Post - {y}') for y in x];far=lambda to:[(COPY,'NX_POST_TO',to),*call('Measure')]
    sub('Measure',ALWAYS,[('SET_COUNTER','nx_PostD',0)]+call(*[f'Far {r}' for r in range(1,steps+1)]))
    for r in range(1,steps+1):sub(f'Far {r}',[[('DISTANCE_BETWEEN_OBJ','NX_POST_FLAG','NX_POST_TO',GE,float(r*step))]],[('SET_COUNTER','nx_PostD',r)])
    sub('Weigh',ALWAYS,[('SET_COUNTER','nx_PostK',0),('SET_COUNTER','nx_PostFree',1)]+call(*[f'Which {k}' for k in FLAGS])+far('AI_BASE')+[('SET_COUNTER_TO_COUNTER','nx_PostO','nx_PostD'),('SET_COUNTER_TO_COUNTER','nx_PostNear','nx_PostD')]
        +far('NX_POST_ALLY')+call('Ally Nearer')+[('COUNTER_MATH_COUNTER','nx_PostD',ADD,'nx_PostO'),('SET_COUNTER_TO_COUNTER','nx_PostSum','nx_PostD')]+call(*[f'Enemy {p}' for p in PLAYERS],'Better'))
    for k in FLAGS:sub(f'Which {k}',[[('DISTANCE_BETWEEN_OBJ','NX_POST_FLAG',f'BASE_FLAG_{k}',LT,5.0),('COUNTER',f'nx_PostShut{k}',EQ,0)]],[('SET_COUNTER','nx_PostK',k)])
    sub('Ally Nearer',[[('COUNTER_COUNTER','nx_PostD',LT,'nx_PostNear')]],[('SET_COUNTER_TO_COUNTER','nx_PostNear','nx_PostD')])
    for p in PLAYERS:sub(f'Enemy {p}',[[('PLAYER_HAS_OBJECT_COMPARISON',ALL,GE,1,f'NXTarget{p}')]],[('FIND_HOME_BASE_OF_PLAYER',f'Player_{p}','NX_POST_TO',1),*call('Measure','Enemy Nearer')])
    sub('Enemy Nearer',[[('COUNTER_COUNTER','nx_PostD',LT,'nx_PostNear')]],[('SET_COUNTER','nx_PostFree',0)])
    # nx_PostO 0 or 1 is the own base: that is where the reference points when there is no such flag
    sub('Better',[[('COUNTER','nx_PostK',GE,1),('COUNTER','nx_PostFree',EQ,1),('COUNTER','nx_PostO',GE,2),('COUNTER_COUNTER','nx_PostSum',LT,'nx_PostBest')]],
        [('SET_COUNTER_TO_COUNTER','nx_PostBest','nx_PostSum'),('SET_COUNTER_TO_COUNTER','nx_PostPick','nx_PostK'),(COPY,'NX_POST_PICK','NX_POST_FLAG')])
    return call
def crew(c,f,wait):
    m=c.faction(f);ts=m.teams();src=[d for d in ts if d.get('teamOnCreateScript',(3,''))[1]=='b_Econ_Secure_Camp']
    if len(src)!=1:raise ValueError(f'{f}: expansion team not found')
    m.set_teams(ts+[{**src[0],'teamName':(3,CREW),'teamProductionCondition':(3,'NX BC - Post Builders'),'teamOnCreateScript':(3,'NX Post - Go'),'teamProductionPriority':(1,126),
                     'teamUnitMaxCount1':(1,1),'teamInitialIdleSeconds':(1,0),'teamIsAIRecruitable':(0,0)}])
    m.add(m.make('NX Post - Go',ALWAYS,[('SET_MILLISECOND_TIMER','nx_PostGo',wait+60.0),('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',T,'NX Post - Walk')],sub=True),
          m.make('NX Post - Walk',ALWAYS,[(MOVE,T,'NXPostPin',ME),('TEAM_GUARD_FOR_SECONDS',T,int(wait)),('TEAM_STOP_AND_DISBAND',T)],sub=True))
def rest(c,A,tired,again):
    """Isengard and Mordor have no Well: a hurt team of theirs goes to an ally's, out of a lost fight or once no enemy is near."""
    # A subroutine knows <This Team> when a team hook calls it, but not when a sequential script does, so the hook picks the sequential script.
    name="b_AIAttack - Retreat if can't path to attacker";home=(MOVE,T,'Tactical_Markers',ME);go='TEAM_EXECUTE_SEQUENTIAL_SCRIPT';acts=A.actions(need(A,'NX Retreat'))
    if acts.count(home)!=1:raise ValueError('retreat changed')
    if edit_actions(A,lambda n,p:('CALL_SUBROUTINE','NX Post - Fall Back') if (n,*p)==(go,T,'NX Retreat') else None,only={name})!=1:raise ValueError('retreat hook changed')
    A.add(A.make('NX Post - Fall Back',[[('COUNTER','nx_PostAllyWell',EQ,1)]],[(go,T,'NX Retreat To Well'),('SET_MILLISECOND_TIMER','nx_PostRest',float(again)),('INCREMENT_COUNTER',1,'nx_PostGuests')],els=[(go,T,'NX Retreat')],sub=True),
          A.make('NX Retreat To Well',ALWAYS,[(MOVE,T,'NX Post Wells',AL) if x==home else x for x in acts],sub=True),
          A.make('NX Post - Rested',ALWAYS,[('SET_MILLISECOND_TIMER','nx_PostRest',1.0)],oneshot=True,hard_only=True))
    calm=[('EVAL_TEAM_HEALTH',T,LE,int(tired)),('TEAM_THREAT_LEVEL',T,LT,8.0,350.0),('TEAM_STATE_IS_NOT',T,'AI_RETREATING'),('COUNTER','nx_WellIn',NE,1),('COUNTER','nx_PostAllyWell',EQ,1),('TIMER_EXPIRED','nx_PostRest')]
    hook=need(A,name);hook.kids.insert(len(groups(hook)),e.C('OrCondition',1,b'',leafs(A,'Condition',calm)))
def meet_there(c,meet):
    """A push first meets at the outpost for `meet` seconds: battalions are healed and refilled, and allies who launched together go on together."""
    go='TEAM_EXECUTE_SEQUENTIAL_SCRIPT';via={1:ME,2:AL}                                    # nx_PostVia: whose outpost
    for f,m in c.SK.items():
        for R in feature('target').ROUTES:
            for d in PLAYERS:
                run=f'{R} @{d}';start=f'NX {R} >{d}';acts=m.actions(need(m,run));i=next(i for i,a in enumerate(acts) if a[0]==MOVE)
                if m.actions(need(m,start))!=[(go,T,run)]:raise ValueError(f'{f}: {start} changed')
                for v,who in via.items():m.add(m.make(f'{run} via {v}',ALWAYS,acts[:i]+[(MOVE,T,'NXPostPin',who),('TEAM_IDLE_FOR_SECONDS',T,int(meet))]+acts[i:],sub=True))
                m.add(*[m.make(f'{start} via {v}',[[('COUNTER','nx_PostVia',EQ,v)]],[(go,T,f'{run} via {v}' if v else run)]+([('INCREMENT_COUNTER',1,'nx_PostMeets')] if v else []),sub=True) for v in(0,*via)])
                edit_actions(m,lambda n,p:('CALL_SUBROUTINE',f'{start} via 0') if n==go else None,only={start})
                need(m,start).kids+=leafs(m,'ScriptAction',[('CALL_SUBROUTINE',f'{start} via {v}') for v in via])
def apply(c,meet=15,tired=65,again=120,survey=40.0,go=150.0,wait=90.0,give_up=480.0,quiet=10.0,step=150,steps=30):
    feature('summon').distance_between_obj();S=feature('swap_buildings');E=c.lib('ai_economy_execution');pins(c);lists(c)
    on=ON+[('COUNTER','nx_PostOn',EQ,1)];mine=on+[('COUNTER','nx_Post',GE,1)];up=('COUNTER','nx_PostStands',EQ,1);down=('COUNTER','nx_PostStands',EQ,0);safe=('COUNTER','nx_PostSafe',EQ,1)
    sub=lambda n,when,do,els=():E.add(E.make(f'NX Post - {n}',when,do,els=els,sub=True))
    run=lambda n,when,do,els=(),every=0,**k:E.add(E.make(f'NX Post - {n}',when,do,els=els,every=every,hard_only=True,**k))
    call=choose(sub,step,steps);n0=lambda *x:[('SET_COUNTER',f'nx_Post{y}',0) for y in x]
    # any AI notes which flags it leaves alone
    run('Listen',[ON],call(*[f'Hear {k}' for k in FLAGS],'Hear Ask','Hear Well')+[('SET_COUNTER','nx_PostVia',0)]+call('Via Ally','Via Own'),every=2)
    sub('Via Ally',[[('COUNTER','nx_PostAllyWell',EQ,1)]],[('SET_COUNTER','nx_PostVia',2)]);sub('Via Own',[[up,('COUNTER','nx_PostWell',EQ,1),safe]],[('SET_COUNTER','nx_PostVia',1)])
    for k in FLAGS:
        # shut: an ally has asked for it, or the money is needed for the chosen one first
        sub(f'Hear {k}',[[('PLAYER_HAS_OBJECT_COMPARISON',AL,GE,1,sig(k)[0])],[('COUNTER','nx_Post',GE,1),('COUNTER','nx_Post',NE,k),down,safe]],[('SET_COUNTER',f'nx_PostShut{k}',1)],[('SET_COUNTER',f'nx_PostShut{k}',0)])
        for g in groups(need(E,f'be_Econ Try Unpacking Camp {k}')):g.kids.append(E._leaf('Condition',('COUNTER',f'nx_PostShut{k}',EQ,0)))
        for g in groups(need(E,f'ee_Check Expansion {k}')):g.kids.append(E._leaf('Condition',('COUNTER','nx_PostHold',NE,k)))   # the plots of the chosen outpost wait for the Well and the statue
    sub('Hear Ask',[[('PLAYER_HAS_OBJECT_COMPARISON',AL,GE,1,'NXPostAsk')]],[('SET_COUNTER','nx_PostAsked',1)],[('SET_COUNTER','nx_PostAsked',0)])
    for g in groups(need(E,'e_BC_Vacant_Camp_Plot_Available and Desired')):g.kids.append(E._leaf('Condition',('COUNTER','nx_PostAsked',EQ,0)))   # their expansion team would stand on the flag
    sub('Hear Well',[[('PLAYER_HAS_OBJECT_COMPARISON',AL,GE,1,'NXPostOpen')]],[('SET_COUNTER','nx_PostAllyWell',1)],[('SET_COUNTER','nx_PostAllyWell',0)])
    A=c.lib('ai_attack_execution');rest(c,A,tired,again)
    if meet:meet_there(c,meet)
    # choosing
    for f in KEEP:run(f'Start {f}',[ON+[('SKIRMISH_PLAYER_FACTION',ME,f)]],[('SET_COUNTER','nx_PostOn',1),*n0('','Stands','Well','Statue','Hold','Save'),('SET_MILLISECOND_TIMER','nx_PostLook',survey-15.0),('SET_MILLISECOND_TIMER','nx_PostSurvey',survey),('SET_MILLISECOND_TIMER','nx_PostGo',go)],oneshot=True)
    # without an ally the own base stands in for his, and the nearest outpost wins; half a minute in, every start base is unpacked
    run('Ally Base',[on+[('TIMER_EXPIRED','nx_PostLook')]],[(COPY,'NX_POST_ALLY','AI_BASE'),(NEAR,'NX Post Bases',AL,'AI Base Team','NX_POST_ALLY'),('CREATE_REINFORCEMENT_TEAM_AT_UNIT_POSITION',ALLY,'NX_POST_ALLY')],oneshot=True,every=2)
    look=lambda who,team:[(COPY,'NX_POST_FLAG','AI_BASE'),(NEAR,'NX Post Flags',who,team,'NX_POST_FLAG'),*call('Weigh')]
    run('Survey',[on+[('COUNTER','nx_Post',EQ,0),('TIMER_EXPIRED','nx_PostSurvey')]],call(*[f'Hear {k}' for k in FLAGS])+[('SET_COUNTER','nx_PostBest',999),('SET_COUNTER','nx_PostPick',0)]
        +[x for who in('PlyrCivilian',ME) for team in(ALLY,'AI Base Team') for x in look(who,team)]+call(*[f'Take {k}' for k in FLAGS]),every=10)
    for k in FLAGS:sub(f'Take {k}',[[('COUNTER','nx_PostPick',EQ,k)]],[('SET_COUNTER','nx_Post',k),(COPY,'NX_POST_BASE','NX_POST_PICK'),('CREATE_REINFORCEMENT_TEAM_AT_UNIT_POSITION',PIN,'NX_POST_BASE'),c.mark(*sig(k),95),*(feature('ping').at(f'BASE_FLAG_{k}') if c.has('ping') else ()),
                                                                              ('SET_COUNTER','nx_PostGone',0),('SET_MILLISECOND_TIMER','nx_PostGiveUp',give_up)])
    let_go=[('TEAM_DELETE',PIN),('TEAM_DELETE',sig(1)[1]),('TEAM_DELETE',ASK),('TEAM_DELETE',OPEN),*n0('','Stands','Well','Statue','Hold','Save'),('INCREMENT_COUNTER',1,'nx_PostLetGo'),('SET_MILLISECOND_TIMER','nx_PostSurvey',90.0)]
    run('Let Go',[mine+[('COUNTER','nx_PostGone',GE,20)],mine+[down,('TIMER_EXPIRED','nx_PostGiveUp')]],let_go,every=3)     # an enemy holds it for a minute, or it was never paid for
    # what stands there. A reference without an object of this player finds the one another AI has given that name, so each test asks whose it is.
    run('Watch',[mine],[(COPY,'NX_POST_KEEP','AI_BASE'),(NEAR,'NX Post Keeps',ME,PIN,'NX_POST_KEEP'),*call('See Keep','See Well','See Statue','See Danger','See Owner')],every=3)
    see=lambda n,when,x:sub(n,when,[('SET_COUNTER',f'nx_Post{x}',1)],[('SET_COUNTER',f'nx_Post{x}',0)])
    see('See Keep',[[('DISTANCE_BETWEEN_OBJ','NX_POST_KEEP','NX_POST_BASE',LT,150.0)]],'Stands')
    see('See Well',[[up,('NAMED_OWNED_BY_PLAYER','NX_POST_WELL',ME)]],'Well');see('See Statue',[[up,('NAMED_OWNED_BY_PLAYER','NX_POST_STATUE',ME)]],'Statue')
    see('See Danger',[[('TEAM_THREAT_LEVEL',PIN,LT,quiet,400.0)]],'Safe')
    sub('See Owner',[[('NAMED_OWNED_BY_PLAYER','NX_POST_BASE',w)] for w in('PlyrCivilian',ME)],n0('Gone'),[('INCREMENT_COUNTER',1,'nx_PostGone')])
    run('Ask',[mine+[down,('PLAYER_HAS_OBJECT_COMPARISON',ME,EQ,0,'NXPostAsk')]],[c.mark('NXPostAsk',ASK,95)],every=2)
    run('Thanks',[mine+[up,('PLAYER_HAS_OBJECT_COMPARISON',ME,GE,1,'NXPostAsk')]],[('TEAM_DELETE',ASK),('INCREMENT_COUNTER',1,'nx_PostTaken')],every=2)
    welcome=[up,('COUNTER','nx_PostWell',EQ,1),safe]                                        # the sign for allies to come
    run('Open',[mine+welcome+[('PLAYER_HAS_OBJECT_COMPARISON',ME,EQ,0,'NXPostOpen')]],[c.mark('NXPostOpen',OPEN,95)],every=2)
    run('Close',[mine+[('PLAYER_HAS_OBJECT_COMPARISON',ME,GE,1,'NXPostOpen'),x] for x in(down,('COUNTER','nx_PostWell',EQ,0),('COUNTER','nx_PostSafe',EQ,0))],[('TEAM_DELETE',OPEN)],every=2)
    # taking and building
    for f in KEEP:crew(c,f,wait)
    A.add(A.make('NX BC - Post Builders',[mine+[down,safe,('TIMER_EXPIRED','nx_PostGo'),('COUNTER','g_Economy_Current_Money',GE,800),*S.CALM]],[('NO_OP',)],sub=True))
    run('Pay',[mine+[down,('NAMED_BASE_UNPACKABLE_FOR_PLAYER','NX_POST_BASE',ME)]],[('CALL_SUBROUTINE','be_Econ_Try_Unpacking_Camps')],every=1)
    site=[up,safe,('CAN_BUILD_AT_BASE',ME,'NX_POST_BASE'),S.credits(250)]
    for f in KEEP:
        run(f'Well {f}',[mine+[('SKIRMISH_PLAYER_FACTION',ME,f),*site,('COUNTER','nx_PostWell',EQ,0)]],[('BUILD_BASE_BUILDING',WELL[f],'NX_POST_BASE','NX_POST_WELL'),('SET_COUNTER','nx_PostWell',1),('INCREMENT_COUNTER',1,'nx_PostWells')],every=2)
        run(f'Statue {f}',[mine+[('SKIRMISH_PLAYER_FACTION',ME,f),*site,('COUNTER','nx_PostWell',EQ,1),('COUNTER','nx_PostStatue',EQ,0)]],[('BUILD_BASE_BUILDING',STATUE[f],'NX_POST_BASE','NX_POST_STATUE'),('SET_COUNTER','nx_PostStatue',1),('INCREMENT_COUNTER',1,'nx_PostStatues')],every=2)
    # teams and upgrades wait while the builders stand at the flag, and while a building is missing
    run('Save',[mine],n0('Save','Hold')+call('Save Keep','Save Rest','Hold'),every=2)
    sub('Save Keep',[[down,safe,('TEAM_HAS_UNITS',CREW)]],[('SET_COUNTER','nx_PostSave',850)])
    sub('Save Rest',[[up,safe,('CAN_BUILD_AT_BASE',ME,'NX_POST_BASE'),('COUNTER',f'nx_Post{x}',EQ,0)] for x in('Well','Statue')],[('SET_COUNTER','nx_PostSave',300)])
    sub('Hold',[[('COUNTER',f'nx_Post{x}',EQ,0)] for x in('Well','Statue')],[('SET_COUNTER_TO_COUNTER','nx_PostHold','nx_Post')])
    D=c.lib('ai_desires');need(D,'NX - Team Money').kids+=leafs(D,'ScriptAction',[('COUNTER_MATH_COUNTER','nx_TeamMoney',ADD,'nx_PostSave')])

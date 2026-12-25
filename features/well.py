from core import *
from build import feature
import re
DOC='Gondor and Rohan build one Well (minute `at`/60, again when it is lost); battalions down to `hurt`% of their soldiers (`tired`% when no enemy is near) leave the army for it one by one, wait there until `ready`% (at most twice `limit` seconds) and join the next push'
ORDER=160                                 # after every feature that adds or changes attack teams
NEEDS=('retreat','swap_buildings','heroes_with_army')
# A Well heals 4% a second within 220 and puts one soldier every 5 seconds into the first battalion within 200 that lacks one. It asks
# for nothing else: the battalion may be an ally's, walking or fighting, combined or upgraded. So the nearest Well of the team is used.
WELL={'Gondor':('GondorWell','GondorFarm'),'Rohan':('RohanWell','RohanFarm')}
# Only these fight away from home. A push follows a route while its team exists, so one battalion must stay in it; the hunt team has none.
ROUTES=[f'AI Attack {w} - {k}' for w in('Weakpoint','NonWeakpoint') for k in('Infantry','Archers','Cavalry')];HUNT='AI Attack Hunt Team'
STOCK="b_AIAttack - Retreat if can't path to attacker"
FOOT,RIDERS='NX Well Foot','NX Well Riders'                       # healed battalions, waiting at the Well for the next launch
LIKE={'Gondor':('Attack - Basic Team 4','Attack - Cavalry Team Base'),'Rohan':('Attack - Peasant Team Base','Attack - Cavalry Team Base')}
ONE,FIT,STAY,NEW,OLD='NX Well One','NX Well Fit','NX Well Stay','NX Well Hurt','NX Well Hurt Old'
AGGRESSIVE,PASSIVE=2,-3                   # a battalion takes the attitude of the team it is moved to
LIST,HORSES,WELLS='NX Well Battalions','NX Well Horses','NX Well Wells'
ANY=('COUNTER','nx_WellAny',EQ,1)          # this player or an ally has a Well
def walk(t):return ('TEAM_MOVE_TO_NEAREST_OBJECT_OF_TYPE_OWNED_BY_PLAYER',t,WELLS,ALL)
def battalions(f):
    n={n for p in INI.glob('object/goodfaction/**/*.ini') for n in re.findall(rf'^(?:Object|ChildObject)\s+({f}\w*Horde\w*)',p.read_text('latin1'),re.M)}
    n={x for x in n if not re.search('Summoned|Oathbreaker|Trebuchet|Test',x)}
    if len(n)<8:raise ValueError(f'{f}: battalions {sorted(n)}')
    return sorted(n)
def build_it(c,f,S,at,keep):
    m=c.faction(f);well,farm=WELL[f];here=ON+[('SKIRMISH_PLAYER_FACTION',ME,f)];none=[S.own(EQ,0,well),('TIMER_EXPIRED','nx_WellDue')]
    m.add(m.make(f'NX Well Clock {f}',[here],[('SET_MILLISECOND_TIMER','nx_WellDue',float(at))],oneshot=True),
          # 45 s: a building under construction does not count as owned
          m.make(f'NX Well Build {f}',[here+none+[('COUNTER','nx_Swap',EQ,0),S.credits(250),('CAN_BUILD_AT_BASE',ME,S.SITE),*S.CALM]],
                 [('BUILD_BASE_BUILDING',well,S.SITE,'NX_WELL'),('SET_MILLISECOND_TIMER','nx_WellDue',45.0),('INCREMENT_COUNTER',1,'nx_WellBuilt')],every=2,hard_only=True))
    S.rotate(c,f,'FarmToWell',farm,well,250,[none],keep=keep,spare=50)
def visits(c,f,hurt,tired,ready,limit,steps,every):
    m=c.faction(f);here=ON+[('SKIRMISH_PLAYER_FACTION',ME,f)]
    N=lambda x:f'NX Well {x} {f}';call=lambda *x:[('CALL_SUBROUTINE',N(y)) for y in x];count=lambda x:('INCREMENT_COUNTER',1,f'nx_Well{x}')
    take=lambda a,b,n=1,l=LIST:('TEAM_RECRUIT_UNITS_FROM_TEAM',a,n,l,b)
    sub=lambda name,when,do,els=():m.make(N(name),when,do,els=els,sub=True)
    join=lambda t:[take(RIDERS,t,20,HORSES),('TEAM_MERGE_INTO_TEAM',t,FOOT)]
    # Passive before the order to walk: a battalion that is made passive while it has a target drops the target and every order with it.
    calm=('COUNTER','nx_WellAlarm',EQ,0);go=[('TEAM_CHANGE_OBJECT_STATUS',ONE,'HUNT_WHEN_IDLE',0),('TEAM_SET_ATTITUDE',ONE,PASSIVE),walk(ONE),('TEAM_MERGE_INTO_TEAM',ONE,NEW),count('Sent')]
    # Conditions know a team's health only as living soldiers over full size, so battalions are taken out one at a time and judged alone,
    # all in one frame: the ones that stay go through a second team, or the same one would be taken again.
    m.add(m.make(N('Lists'),ALWAYS,[('OBJECTLIST_ADDOBJECTTYPE',LIST,x) for x in battalions(f)]+[('OBJECTLIST_ADDOBJECTTYPE',HORSES,x) for x in battalions(f) if re.search('Knight|Rohirrim',x)]+[('OBJECTLIST_ADDOBJECTTYPE',WELLS,w) for w,_ in WELL.values()]+[('SET_COUNTER','nx_WellAny',0),('SET_COUNTER','nx_WellAlarm',0),('SET_COUNTER','nx_WellIn',1)],oneshot=True,hard_only=True),
          m.make(N('Any'),[here+[('PLAYER_HAS_OBJECT_COMPARISON',ALL,GE,1,w)] for w,_ in WELL.values()],[('SET_COUNTER','nx_WellAny',1)],els=[('SET_COUNTER','nx_WellAny',0)],every=2,hard_only=True),
          m.make(N('Sort'),[here+[ANY,calm,('COUNTER','nx_PingGo',NE,1)]],call(*[f'Look {t}' for t in(HUNT,*ROUTES)]),every=every,hard_only=True),
          *[sub(f'Look {t}',[[('EVAL_TEAM_HEALTH',t,LT,95),('TEAM_HAS_UNITS',t)]],call(*[f'Pull {t}']*steps,f'Back {t}',*[f'March {t}']*(t!=HUNT))) for t in(HUNT,*ROUTES)],
          # despite its name this condition is true when the team has MORE than that many units of the kind
          *[sub(f'Pull {t}',[[('TEAM_HAS_UNITS',t) if t==HUNT else ('TEAM_HAS_FEWER_THAN_X_UNITS_WITH_KINDOF',t,1,'HORDE')]],[take(ONE,t)]+call('Judge')) for t in(HUNT,*ROUTES)],
          *[sub(f'Back {t}',[[('TEAM_HAS_UNITS',FIT)]],[('TEAM_MERGE_INTO_TEAM',FIT,t)]) for t in(HUNT,*ROUTES)],
          *[sub(f'March {t}',[[('TEAM_HAS_CUSTOM_STATE',t,'AI_ADVANCING')]],[('TEAM_SET_ATTITUDE',t,0)]) for t in ROUTES],
          sub('Judge',[[('TEAM_HAS_UNITS',ONE),('EVAL_TEAM_HEALTH',ONE,LE,hurt)],[('TEAM_HAS_UNITS',ONE),('EVAL_TEAM_HEALTH',ONE,LE,tired),('TEAM_THREAT_LEVEL',ONE,LT,1.0,350.0)]],go,[('TEAM_MERGE_INTO_TEAM',ONE,FIT)]),
          # the waiting teams are one or two battalions: they go as a whole. Below half, because a battalion just leaving its factory counts as 0%.
          m.make(N('Team Goes'),[here+[ANY,calm,('COUNTER','nx_PingGo',NE,1),('EVAL_TEAM_HEALTH',T,GT,0),('EVAL_TEAM_HEALTH',T,LT,min(hurt,50))]],[('TEAM_CHANGE_OBJECT_STATUS',T,'HUNT_WHEN_IDLE',0),('TEAM_SET_ATTITUDE',T,PASSIVE),walk(T),count('TeamSent'),('TEAM_MERGE_INTO_TEAM',T,NEW)],sub=True,every=2,hard_only=True),
          m.make(N('Ready'),[here+[ANY,calm]],call(f'See {NEW}',f'See {OLD}'),every=3,hard_only=True),
          *[sub(f'See {t}',[[('TEAM_HAS_UNITS',t)]],call(*[f'Try {t}']*steps)+[('TEAM_MERGE_INTO_TEAM',STAY,t)]) for t in(NEW,OLD)],
          *[sub(f'Try {t}',[[('TEAM_HAS_UNITS',t)]],[take(ONE,t)]+call('Judge Ready')) for t in(NEW,OLD)],
          sub('Judge Ready',[[('TEAM_HAS_UNITS',ONE),('EVAL_TEAM_HEALTH',ONE,GE,ready)]],join(ONE)+[count('Healed')],[('TEAM_MERGE_INTO_TEAM',ONE,STAY)]),
          m.make(N('Limit'),[here],join(OLD)+[('TEAM_MERGE_INTO_TEAM',NEW,OLD)],every=limit,hard_only=True),
          # enemies in the base, or no Well: whoever waits there fights, and nobody else is sent
          m.make(N('Alarm'),[here+[calm,('COUNTER',f'g_Defense_MainBase_{s}_Threat - Hard',GE,25)] for s in('Front','Back','Left','Right','Center')],join(NEW)+join(OLD)+[('SET_COUNTER','nx_WellAlarm',1),count('Alarms')],every=2,hard_only=True),
          m.make(N('All Clear'),[here+[('COUNTER','nx_WellAlarm',EQ,1),*feature('swap_buildings').CALM]],[('SET_COUNTER','nx_WellAlarm',0),walk(FOOT),walk(RIDERS)],every=2,hard_only=True),
          m.make(N('Lost'),[here+[('COUNTER','nx_WellAny',EQ,0)]],join(NEW)+join(OLD),every=5,hard_only=True),
          m.make(N('Wait'),ALWAYS,[('TEAM_SET_STATE',T,'AI_DEFENDING')],sub=True))
def teams(c,f):
    seq=next(d for d in c.M['ai_initialize'].teams() if d['teamName'][1]=='AI Sequencer');mine=f'NX Well Team Goes {f}';n=0
    for m in(c.faction(f),c.SK[f]):
        ts=m.teams()
        for d in ts:
            if d['teamName'][1].startswith(('Hero','Late Game','Patrol')):continue
            hooks=[d.get(f'teamGenericScriptHook{i}',(3,''))[1] for i in range(32)]
            if STOCK in hooks:d[f"teamGenericScriptHook{hooks.index('')}"]=(3,mine);n+=1
        if m is c.faction(f):
            team=lambda name,mood:{**seq,'teamName':(3,name),'teamAggressiveness':(1,mood),'teamProductionPriority':(1,1000),'teamIsAIRecruitable':(0,0)}
            ts+=[team(ONE,AGGRESSIVE),team(FIT,AGGRESSIVE),team(STAY,PASSIVE),team(NEW,PASSIVE),team(OLD,PASSIVE)]
            for name,like in zip((FOOT,RIDERS),LIKE[f]):
                src=next(d for d in ts if d['teamName'][1]==like)
                ts.append({**{k:v for k,v in src.items() if not k.startswith(('teamUnit','teamProductionCondition'))},'teamName':(3,name),'teamMaxInstances':(1,1),'teamOnCreateScript':(3,f'NX Well Wait {f}')})
        m.set_teams(ts)
    if n<15:raise ValueError(f'{f}: only {n} teams with the stock retreat hook')
    c.say(f,'teams that go to the Well when hurt:',n)
def no_retreat(c):
    """The rule of `retreat` (home, wait, hunt again) stays for the factions without a Well."""
    A=c.lib('ai_attack_execution');g=[g for g in groups(need(A,STOCK)) if any(read(A,k)[0]=='EVAL_TEAM_HEALTH' for k in g.kids)]
    if len(g)!=1:raise ValueError('retreat changed')
    g[0].kids.append(A._leaf('Condition',('COUNTER','nx_WellIn',NE,1)))
def heroes(c):
    """A hurt hero goes to the nearest Well instead of home. A waiting hero goes on from the middle of the base to the player's own Well (no order is given for a type he does not own)."""
    H=c.lib('lib_hero_behaviors');move='TEAM_MOVE_TO_NEAREST_OBJECT_OF_TYPE_OWNED_BY_PLAYER';home=(move,T,'BaseDefenseNode5',ME);go='TEAM_EXECUTE_SEQUENTIAL_SCRIPT'
    acts=H.actions(need(H,'NXH Go Home'));wait=need(H,'NXH Wait')
    if home not in acts or home not in H.actions(wait):raise ValueError('heroes_with_army changed')
    wait.kids+=leafs(H,'ScriptAction',[(move,T,w,ME) for w,_ in WELL.values()])
    # Chosen before the sequential script starts: a subroutine called from inside one does not know <This Team>.
    if edit_actions(H,lambda n,p:('CALL_SUBROUTINE','NXH Go Heal') if (n,*p)==(go,T,'NXH Go Home') else None,only={'NXH Flee'})!=1:raise ValueError('NXH Flee changed')
    H.add(H.make('NXH Go Heal',[[ANY]],[(go,T,'NXH Go To Well')],els=[(go,T,'NXH Go Home')],sub=True),
          H.make('NXH Go To Well',ALWAYS,[walk(T) if a==home else a for a in acts],sub=True))
def apply(c,at=180,keep=2,hurt=60,tired=75,ready=90,limit=90,steps=10,every=3):
    S=feature('swap_buildings')
    for f in WELL:build_it(c,f,S,at,keep);teams(c,f);visits(c,f,hurt,tired,ready,limit,steps,every)
    no_retreat(c);heroes(c)

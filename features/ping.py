from core import *
import re
DOC='beacons between the AI and human allies: its army holds a friendly spot for `hold` seconds or gathers for an attack on an enemy place, with siege engines following the attack, and it marks its own pushes and calls for help with a beacon, at most one in `gap` seconds; games without a human ally are unchanged'
ORDER=170                                 # after every feature that starts a push
NEEDS=('target','mass','retreat')
# A beacon lives 8 s and scripts cannot tell an old one from a new one, so the human's own script library (it runs for every human, in
# skirmish and online) turns each new beacon into one short-lived invisible signal, NXPing<start position>, which the AIs watch.
# No script here has an interval of its own: for each script that has one the engine draws a random number when the map loads, so one
# more changes the whole game. Timers do that job, and a game without a human ally stays the same game, step by step.
BEACON='MultiplayerBeacon'
FLAGS={**{f'BASE_FLAG_{k}':900 for k in range(1,17)},**{f'ECON_FLAG_{k}':350 for k in range(1,19)}};STARTS=range(1,9)     # every base, outpost and plot has a flag; how far its buildings reach
PING,PLACE=20,'NXPing Place'              # value of nx_Dest that sends a push to the beacon; the team that marks the place of the beacon
HUNT='AI Attack Hunt Team';ARMY=[f'AI Attack {w} - {k}' for w in('Weakpoint','NonWeakpoint') for k in('Infantry','Archers','Cavalry')]
MOVE='TEAM_MOVE_TO_NEAREST_OBJECT_OF_TYPE_OWNED_BY_PLAYER';AT='CREATE_REINFORCEMENT_TEAM_AT_UNIT_POSITION';THERE,WALK='NX_PINGED','NX_PING_WALK'
call=lambda *names:[('CALL_SUBROUTINE',f'NXPing {n}') for n in names]
timer=lambda n,s:('SET_MILLISECOND_TIMER',f'nx_Ping{n}',float(s));over=lambda n:('TIMER_EXPIRED',f'nx_Ping{n}')
count=lambda n:('INCREMENT_COUNTER',1,f'nx_Ping{n}');has=lambda who,cmp,n,what:('PLAYER_HAS_OBJECT_COMPARISON',who,cmp,n,what)
def at(unit):
    """Actions that put a beacon of this AI at a unit or flag, for other features: `if c.has('ping'):do+=feature('ping').at('BASE_FLAG_3')`.
    Nothing happens without a human ally, with a human enemy, or within `gap` seconds of the AI's last beacon."""
    return [('SET_UNIT_REFERENCE','NX_PING_AT',unit)]+call('Send')
def teams(c,lib,units):
    """Teams of one object that can be created at the position of a unit."""
    like=next(d for d in c.lib('ai_opposition').teams() if d['teamName'][1]=='Threat Finder - Center')
    like={k:v for k,v in like.items() if not k.startswith('teamGenericScriptHook')};m=c.lib(lib)
    m.set_teams(m.teams()+[{**like,'teamName':(3,n),'teamUnitType1':(3,u)} for n,u in units.items()])
    for n,u in units.items():
        if u!=BEACON:c.markers[u]='NXPing Objects'
def human(c):
    c.human=True;m=c.lib('multiplayer_human');make=lambda n,when,do,**k:m.make(f'NXPing {n}',when,do,**k);LAST,helper='NXPing Last',has(AL,GE,1,'NXPingSelf')     # without an AI ally nothing happens to the beacons
    teams(c,'multiplayer_human',{LAST:'NXPingLast','NXPing Human':'NXPingHuman',**{f'NXPing New {p}':f'NXPing{p}' for p in STARTS}})
    m.add(*[make(f'Human {p}',[[('START_POSITION_IS',ME,p)]],[('SET_COUNTER','nx_PingMe',p),timer('Gap',1),('CREATE_OBJECT','NXPingHuman','NXPing Human',(30.0,30.0,0.0),0)],oneshot=True) for p in STARTS],
          make('New',[[helper,has(ME,GE,1,BEACON),has(ME,EQ,0,'NXPingLast'),over('Gap')]],[('SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER',BEACON,ME,'NXPing Human','NX_PING_NEW'),(AT,LAST,'NX_PING_NEW'),timer('Gap',3)]+call(*[f'Signal {p}' for p in STARTS])),
          *[make(f'Signal {p}',[[('COUNTER','nx_PingMe',EQ,p)]],[(AT,f'NXPing New {p}','NX_PING_NEW'),timer('Off',2.5),('ENABLE_SCRIPT',f'NXPing Off {p}')],sub=True) for p in STARTS],
          *[make(f'Off {p}',[[over('Off')]],[('TEAM_DELETE',f'NXPing New {p}')],oneshot=True,active=False) for p in STARTS],
          # the latest beacon counts: with two on the map the one already handled goes
          make('Second',[[helper,has(ME,GE,2,BEACON),has(ME,GE,1,'NXPingLast')]],[('SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER',BEACON,ME,LAST,'NX_PING_OLD'),('NAMED_DELETE','NX_PING_OLD'),('TEAM_DELETE',LAST)]),
          make('None',[[has(ME,EQ,0,BEACON),has(ME,GE,1,'NXPingLast')]],[('TEAM_DELETE',LAST)]))
def react(c,m,f,hold,siege,again):
    make=lambda n,when,do,els=(),**k:m.make(f'NXPing {n}',when,do,els=els,hard_only=True,**k);sub=lambda n,when,do,els=():m.make(f'NXPing {n}',when,do,els=els,sub=True)
    attack=('COUNTER','nx_PingAttack',EQ,1);on=('FLAG','nx_PingOn',1)
    wait=lambda s:[('SET_MILLISECOND_TIMER',t,float(s)) for t,n in(('nx_HelpHold','target'),('nx_Regroup','mass'),('nx_AllyJoin','allies'),('nx_HelpAnswer','help')) if c.has(n)]
    march=lambda state:[('TEAM_STOP',T),('TEAM_SET_STATE',T,state),('TEAM_CHANGE_OBJECT_STATUS',T,'HUNT_WHEN_IDLE',0),('TEAM_SET_ATTITUDE',T,0),('TEAM_SET_CUSTOM_STATE',T,'AI_ADVANCING',1),('TEAM_SET_CUSTOM_STATE',T,'AI_ASSAULTING',0),(MOVE,T,'NXPingPlace',ME),('TEAM_SET_ATTITUDE',T,2)]
    # a sequential script waits until the team has finished the one before, so that one is stopped first
    halt=lambda t:('TEAM_STOP_SEQUENTIAL_SCRIPT',t);go=lambda t:call(f'Go {t}')
    # What happens on arrival is part of the sequential script itself: in a subroutine called from one, <This Team> is nobody.
    stay=[('TEAM_SET_STATE',T,THERE),('TEAM_GUARD_FOR_SECONDS',T,hold)];storm=[('TEAM_SET_CUSTOM_STATE',T,'AI_ASSAULTING',1),('TEAM_SET_CUSTOM_STATE',T,'AI_ADVANCING',0),('TEAM_HUNT',T)]
    m.add(make('Ally',[ON+[has(AL,GE,1,'NXPingHuman')]],[('SET_FLAG','nx_PingAlly',1),('SET_FLAG','nx_PingOn',0),timer('Gap',1),timer('Send',1),c.mark('NXPingSelf','NXPing Self',40)],oneshot=True),
          *[make(f'See {p}',[[('FLAG','nx_PingAlly',1),has(AL,GE,1,f'NXPing{p}'),over('Gap')]],[('SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER',f'NXPing{p}',f'Player_{p}','NXPing Self','NX_PING'),timer('Gap',3),count('Seen'),('SET_COUNTER','nx_PingAttack',0)]+call(*[f'Foe {x}' for x in FLAGS],'Accept')) for p in STARTS],
          # Beside an enemy place it means: attack. Anywhere else the army goes there and holds it: that defends an ally's base, and takes a
          # free plot or outpost, because the stock AI buys every place whose flag it holds as soon as it has the money.
          *[sub(f'Foe {x}',[[('DISTANCE_BETWEEN_OBJ','NX_PING',x,LT,float(far)),('NAMED_OWNED_BY_PLAYER',x,EN)]],[('SET_COUNTER','nx_PingAttack',1)]) for x,far in FLAGS.items()],
          # with enemies in its own base it stays, unless the beacon is there
          sub('Accept',[[('UNIT_THREAT_LEVEL','AI_BASE',LT,float(siege),900.0)],[('DISTANCE_BETWEEN_OBJ','NX_PING','AI_BASE',LT,1500.0)],[('COUNTER','nx_Brain',EQ,1)]],     # the native brain fights at home first and goes then
              [('TEAM_DELETE',PLACE),('TEAM_DELETE','NXPing Beacon'),timer('Act',.5),('ENABLE_SCRIPT','NXPing Act')],[count('Refused')]+at('AI_BASE')),
          make('Act',[[over('Act')]],[(AT,PLACE,'NX_PING'),('SET_FLAG','nx_PingOn',1),('SET_COUNTER','nx_PingGo',1),timer('Over',hold),timer('Again',again),('SET_COUNTER','nx_Dest',PING)]+wait(hold)+([('SET_COUNTER','nx_RallyLeft',80)] if c.has('rally') else [])
               +call('Halt')+[('CALL_SUBROUTINE','Launch Attack '),count('Obeyed')]+call('Attack','Hunters','Answer Now'),oneshot=True,active=False),
          sub('Halt',ALWAYS,[halt(t) for t in(HUNT,*ARMY)]),
          # an enemy base can be a minute's march away, and the push after this one follows it there
          sub('Attack',[[attack]],[timer('Over',3*hold),('SET_MILLISECOND_TIMER','nx_HelpHold',3.0*hold),('SET_MILLISECOND_TIMER','nx_Regroup',float(hold))]),
          sub('Hunters',[[('TEAM_HAS_UNITS',HUNT)]],go(HUNT)),
          m.make('NXPing March',ALWAYS,march('AI_ATTACKING')+stay,sub=True),m.make('NXPing March Hunters',ALWAYS,march(WALK)+stay,sub=True),
          m.make('NXPing Storm',ALWAYS,march('AI_ATTACKING')+storm+[('TEAM_MERGE_INTO_TEAM',T,HUNT)],sub=True),m.make('NXPing Storm Hunters',ALWAYS,march(WALK)+storm+[('TEAM_SET_STATE',T,'AI_HUNT')],sub=True),
          *[sub(f'Go {t}',[[attack]],[halt(t),('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',t,'NXPing Storm'+who)],[halt(t),('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',t,'NXPing March'+who)]) for t in(HUNT,*ARMY) for who in(' Hunters' if t==HUNT else '',)],
          # whoever was drawn into a fight on the way goes on when it is over
          make('Again',[[on,over('Again')]],[timer('Again',again)]+call(*[f'Again {t}' for t in(HUNT,*ARMY)])),
          *[sub(f'Again {t}',[[*w,*[('TEAM_STATE_IS_NOT',t,x) for x in(WALK if t==HUNT else 'AI_ATTACKING','AI_RETREATING','NX_DEFENDING')],('TEAM_THREAT_LEVEL',t,LT,5.0,500.0)] for w in((('COUNTER','nx_PingAttack',EQ,0),('TEAM_STATE_IS_NOT',t,THERE)),(('COUNTER','nx_PingAttack',EQ,0),('DISTANCE_BETWEEN_TEAM',t,PLACE,GT,500.0)),(attack,('DISTANCE_BETWEEN_TEAM',t,PLACE,GT,900.0)))],go(t)) for t in(HUNT,*ARMY)],
          make('Over',[[on,over('Over')]],[('SET_FLAG','nx_PingOn',0),('SET_COUNTER','nx_PingGo',0),('SET_COUNTER','nx_PingAttack',0),('TEAM_DELETE',PLACE),('SET_COUNTER_TO_COUNTER','nx_Dest','nx_Team')]+call('Halt')+[('CALL_SUBROUTINE','Launch Attack '),('SET_MILLISECOND_TIMER','nx_Regroup',60.0)]+call('Hunters Go On')),
          sub('Hunters Go On',[[('TEAM_HAS_UNITS',HUNT)]],[('TEAM_SET_STATE',HUNT,'AI_HUNT'),('TEAM_HUNT',HUNT)]))
def announce(c,m,f,gap):
    sub=lambda n,when,do,els=():m.make(f'NXPing {n}',when,do,els=els,sub=True);show=[(AT,'NXPing Beacon','NX_PING_AT'),('PLAY_SOUND_EFFECT','Gui_BeaconPlaced'),timer('Send',gap)]
    # an enemy would see a beacon made by a script, so against humans the AI keeps quiet
    quiet=[('FLAG','nx_PingAlly',1),has(EN,EQ,0,'NXPingHuman')]
    m.add(sub('Send',[quiet+[over('Send')]],show+[count('Sent')]),
          # the native brain answers in its own time: 1 it gathers at home because it is too weak yet, 2 it comes
          sub('Answer Now',[[('COUNTER','nx_Brain',NE,1)]],call('Answer')),
          m.make('NXPing Weak',[quiet+[('COUNTER','nx_WishSay',EQ,1)]],[('SET_COUNTER','nx_WishSay',0),('TEAM_DELETE','NXPing Beacon'),('SET_UNIT_REFERENCE','NX_PING_AT','AI_BASE')]+show+[count('Weak')],hard_only=True),
          m.make('NXPing Coming',[quiet+[('COUNTER','nx_WishSay',EQ,2)]],[('SET_COUNTER','nx_WishSay',0),('TEAM_DELETE','NXPing Beacon'),('SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER','NXPingPlace',ME,PLACE,'NX_PING_AT')]+show+[count('Answered')],hard_only=True),
          sub('Answer',[quiet],[('SET_UNIT_REFERENCE','NX_PING_AT','NX_PING')]+show+[count('Answered')]),
          # allies push together: the first one marks the place for all
          sub('Push',[[has(AL,EQ,0,BEACON)]],call(*[f'Push {p}' for p in STARTS])),*[sub(f'Push {p}',[[('COUNTER','nx_Dest',EQ,p)]],at(f'BASE_FLAG_{p}')) for p in STARTS])
    for name in('a_Launch - Launch Attack - Hard','a_Launch - Launch Attack - Hard Tech 2')+(('NX - Join Ally Push',) if c.has('allies') else ()):
        need(m,name).kids+=leafs(m,'ScriptAction',call('Push'))
    if c.has('defend') and f==FAC[0]:      # one library for all four factions; at() keeps the beacons apart
        D=c.lib('ai_defend_execution');D.add(D.make('NXPing Siege',[[('COUNTER_COUNTER','nx_DefCall',EQ,'nx_Me')]],at('AI_BASE'),sub=True))
        need(D,'NXDef Siege').kids+=leafs(D,'ScriptAction',call('Siege'))
    if c.has('help'):need(m,'NX - Call Help').kids+=leafs(m,'ScriptAction',at('AI_BASE'))
def route(c):
    """The scripts that start a route ask where to go; the beacon is one more answer."""
    A=c.lib('ai_attack_execution');n=0
    A.add(*[A.make(f'NXPing Go{n}',[[('COUNTER','nx_Dest',EQ,PING),('COUNTER','nx_PingAttack',x,1)]],[('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',T,f'NXPing {what}')],sub=True) for n,x,what in(('',NE,'March'),(' Storm',EQ,'Storm'))])
    # a hurt team does not walk home while a human wants it somewhere
    losing=[g for g in groups(need(A,"b_AIAttack - Retreat if can't path to attacker")) if any(read(A,k)[0]=='EVAL_TEAM_HEALTH' for k in g.kids)]
    if not losing:raise ValueError('retreat changed')
    for g in losing:g.kids.append(A._leaf('Condition',('COUNTER','nx_PingGo',NE,1)))
    for s in A.scripts():
        if any(a[0]=='CALL_SUBROUTINE' and re.fullmatch(r'NX be_Attack .+ >0',a[1]) for a in A.actions(s)):
            i=max(i for i,k in enumerate(s.kids) if k.name=='ScriptAction' and read(A,k)[0]=='CALL_SUBROUTINE' and read(A,k)[1][0].startswith('NX be_Attack'))
            s.kids[i+1:i+1]=leafs(A,'ScriptAction',call('Go','Go Storm'));n+=1
    if n<9:raise ValueError(f'only {n} route starters found')
    for g in groups(need(A,'b_AIAttack - Hunt Pulsing 30s')):g.kids+=leafs(A,'Condition',[('TEAM_STATE_IS_NOT',T,x) for x in(THERE,WALK)])
def distance():
    # the engine knows this condition, but no shipped script uses it: number 113, right before the same one for teams
    S=e._signatures();v,ty,_,extra=S['Condition','DISTANCE_BETWEEN_TEAM']
    if ty!=114:raise ValueError(ty)
    S['Condition','DISTANCE_BETWEEN_OBJ']=(v,113,[(14,'s'),(14,'s'),(6,'i'),(1,'f')],extra)
def apply(c,hold=60,siege=40,gap=40,again=5):
    distance();human(c);route(c)
    teams(c,'ai_opposition',{PLACE:'NXPingPlace','NXPing Beacon':BEACON})
    for f,m in c.SK.items():react(c,m,f,hold,siege,again);announce(c,m,f,gap)

from core import *
import re
DOC='the troops waiting at home, with their heroes, go where an ally or the AI itself is under attack: a few teams for a raid on a plot, all of them for a base, and for a siege a push that has met no enemy yet turns back; afterwards they return to their own business'
ORDER=155                                 # after every feature that makes or rehooks attack teams
NEEDS=('target','mass','allies','combos')
# Each AI looks for itself, so human allies are helped too. Every start base and outpost has a flag BASE_FLAG_<n> (n is the start
# position for a start base), every economy plot an ECON_FLAG_<n>; the flag belongs to whoever holds the place.
BASES={k:f'BASE_FLAG_{k}' for k in range(1,17)};PLOTS={20+k:f'ECON_FLAG_{k}' for k in range(1,19)};PLACES={**BASES,**PLOTS};STARTS=range(1,9)
HOME='NX_DEF_HOME';DEFENDING,THERE='NX_DEFENDING','NX_DEF_THERE';HUNTERS,WAITING='AI Attack Hunt Team','NX Combined';MOVE='TEAM_MOVE_TO_NEAREST_OBJECT_OF_TYPE_OWNED_BY_PLAYER'
OLD=('b_Defense - Respond to Main Base Alert','b_Defense - Disband on Main Base Alert Removal')      # the stock alert never fires in a skirmish
NOT=re.compile(r'Artillery|Battering|Creep Hunters|Allies|^Rohirrim$')                 # slow, busy or summoned
spot=lambda k:f'NXDef Spot {k}';radius=lambda k:450.0 if k in BASES else 350.0;run=lambda *n:[('CALL_SUBROUTINE',f'NXDef {x}') for x in n]
def walk(c,name,counter,*then):
    """Script `NXDef <name>`: <This Team> walks to the place whose number is in `counter`, then does `then`."""
    D=c.lib('ai_defend_execution')
    D.add(D.make(f'NXDef {name}',ALWAYS,run(*[f'{name} {k}' for k in PLACES]),sub=True),
          *[x for k in PLACES for x in(D.make(f'NXDef {name} {k}',[[('COUNTER',counter,EQ,k)]],[('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',T,f'NXDef {name} To {k}')],sub=True),
                                       D.make(f'NXDef {name} To {k}',ALWAYS,[('TEAM_STOP',T),(MOVE,T,f'NXDefSpot{k}',ME),*then],sub=True))])
def markers(c):
    """An invisible object on every place, to measure the threat there and to walk to. The engine does not count such an object when it
    asks for a team's units or distance, so distances are measured between the flags."""
    v,_,_,x=e._signatures()['Condition','UNIT_HEALTH'];e._signatures().setdefault(('Condition','DISTANCE_BETWEEN_OBJ'),(v,113,[(14,'s'),(14,'s'),(6,'i'),(1,'f')],x))      # template 113 in script_conditions.cpp
    O=c.lib('ai_opposition');ts=O.teams();like=next(d for d in ts if d['teamName'][1]=='Threat Finder - Center')
    like={k:v for k,v in like.items() if not k.startswith('teamGenericScriptHook')};c.markers.update({f'NXDefSpot{k}':'NXDef Spots' for k in PLACES})
    O.set_teams(ts+[{**like,'teamName':(3,spot(k)),'teamUnitType1':(3,f'NXDefSpot{k}')} for k in PLACES])
    O.add(*[O.make(f'NXDef Mark {k}',[ON+[('NAMED_NOT_DESTROYED',f)]],[('CREATE_REINFORCEMENT_TEAM_AT_UNIT_POSITION',spot(k),f),('SET_COUNTER',f'nx_DefHeld{k}',0)],oneshot=True,hard_only=True) for k,f in PLACES.items()],
          *[O.make(f'NXDef Home {k}',[ON+[('START_POSITION_IS',ME,k)]],[('SET_UNIT_REFERENCE',HOME,BASES[k]),('SET_COUNTER','nx_DefReady',1)],oneshot=True,hard_only=True) for k in STARTS])
def look(c,call,siege,low,reach,steps,crowd,hold,wide,wave,own):
    """Every 2 s: which own or allied place within reach needs the army most; any base comes before a plot."""
    D=c.lib('ai_defend_execution');sub=lambda n,when,do,els=():D.make(f'NXDef {n}',when,do,els=els,sub=True)
    T_,W,I='nx_DefThreat','nx_DefWeight','nx_DefPlace';apart=lambda k,cmp,x:('DISTANCE_BETWEEN_OBJ',HOME,PLACES[k],cmp,float(x));guard=c.has('guard')
    over=[('SET_COUNTER',f'nx_Def{x}',0) for x in('Call','Want','Sent','Claimed')]+[('SET_FLAG',f'nx_Def{x}',0) for x in('On','Base','Siege')]+[('TEAM_DELETE','NXDef Claims')]
    D.add(D.make('NXDef Init',ALWAYS,[('SET_COUNTER',f'nx_Def{x}',0) for x in('Call','Sent','Want','Claimed','Answers','Turned','Calls','Sieges')]+[('SET_COUNTER',f'nx_DefSeen{k}',0) for k in STARTS]
                 +[('SET_FLAG',f'nx_Def{x}',0) for x in('On','Base','Siege')]+[('SET_FLAG','nx_DefWave',0)]+[('SET_MILLISECOND_TIMER',f'nx_Def{x}',1.0) for x in('Over','Pause','WaveIn','WaveOut')],oneshot=True,hard_only=True),
          D.make('NXDef Watch',[ON+[('COUNTER','nx_DefReady',EQ,1)]],[('SET_COUNTER','nx_DefBest',-1000),('SET_COUNTER','nx_DefNew',0),('SET_COUNTER','nx_DefNewThreat',0)]+run('Raid Reset')*guard
                 +run(*[f'Look {k}' for k in PLACES])+run('Quiet','Other','New','Still','Siege','Wave In','Wave Out')+run('Raid Decide')*guard,every=2,hard_only=True),
          # a start base counts as long as its player has a factory, whoever owns the flag once the keep has fallen
          *[D.make(f'NXDef Friend {k}',[ON+[('COUNTER','nx_DefReady',EQ,1),('NAMED_OWNED_BY_PLAYER',BASES[k],ALL),('PLAYER_HAS_OBJECT_COMPARISON',f'Player_{k}',GE,1,'Factory_Buildings')]],[('SET_COUNTER',f'nx_DefFriend{k}',1),('INCREMENT_COUNTER',1,'nx_DefFriends')],oneshot=True,every=2,hard_only=True) for k in STARTS],
          *[sub(f'Look {k}',[[('NAMED_OWNED_BY_PLAYER',f,ALL),apart(k,LT,reach)]]+[[('COUNTER',f'nx_DefFriend{k}',EQ,1),('PLAYER_HAS_OBJECT_COMPARISON',f'Player_{k}',GE,1,'Factory_Buildings'),apart(k,LT,reach)] for _ in(0,) if k in STARTS],[('SET_COUNTER',I,k),*(run(f'Measure {k}') if k in STARTS else [('SET_COUNTER_TO_TEAM_THREAT',T_,spot(k),radius(k))]),*run(f'Gain {k}',f'Less {k}'),('COUNTER_MATH_COUNTER',T_,SUB,f'nx_DefLair{k}'),('SET_COUNTER_TO_COUNTER',W,T_)]
                +([('COUNTER_MATH_VALUE',W,SUB,500)] if k in PLOTS else [])+run('Own Base','Stay',*([f'Seen {k}',f'Ally {k}'] if k in STARTS else ['Rank']))+run('Raid Rank')*guard,[('SET_COUNTER',f'nx_DefHeld{k}',0)]) for k,f in PLACES.items()],
          # creeps living beside a place are no attack: the least that has stood there since the place was taken does not count
          *[x for k in PLACES for x in(sub(f'Gain {k}',[[('COUNTER',f'nx_DefHeld{k}',EQ,0)]],[('SET_COUNTER',f'nx_DefHeld{k}',1),('SET_COUNTER_TO_COUNTER',f'nx_DefLair{k}',T_)]),
                                       sub(f'Less {k}',[[('COUNTER_COUNTER',T_,LT,f'nx_DefLair{k}')]],[('SET_COUNTER_TO_COUNTER',f'nx_DefLair{k}',T_)]))],
          # one measurement a frame: a second one of the same team gives the first one's result again, whatever the radius
          *[sub(f'Measure {k}',[[('PLAYER_HAS_OBJECT_COMPARISON',f'Player_{k}',GE,1,'Factory_Buildings')]],[('SET_COUNTER_TO_TEAM_THREAT',T_,spot(k),wide)],[('SET_COUNTER_TO_TEAM_THREAT',T_,spot(k),radius(k))]) for k in STARTS],
          # the worst attack counts, the own base a little more, and the place they are at already, or they would run to and fro
          sub('Own Base',[[('COUNTER_COUNTER',I,EQ,'nx_Me')]],[('COUNTER_MATH_VALUE',W,ADD,own)]),
          sub('Stay',[[('COUNTER_COUNTER',I,EQ,'nx_DefCall')]],[('COUNTER_MATH_VALUE',W,ADD,20)]),
          # with several allies the nearest goes first: the farther a base, the longer it must have been seen under attack; a base somebody has gone to needs no other, unless the attack is huge
          *[sub(f'Seen {k}',[[('COUNTER',T_,GE,call)]],[('INCREMENT_COUNTER',1,f'nx_DefSeen{k}')],[('SET_COUNTER',f'nx_DefSeen{k}',0)]) for k in STARTS],
          *[sub(f'Ally {k}',[[('COUNTER',x,EQ,k)] for x in('nx_Me','nx_DefCall')]+[[('COUNTER',f'nx_DefSeen{k}',GE,1),('COUNTER','nx_DefFriends',LE,2)]]+[[('COUNTER_COUNTER',f'nx_DefSeen{k}',GE,f'nx_DefFar{k}'),y] for y in(('PLAYER_HAS_OBJECT_COMPARISON',AL,EQ,0,f'NXDefClaim{k}'),('COUNTER',T_,GE,crowd))],run('Rank')) for k in STARTS],
          *[D.make(f'NXDef Far {k}',[ON+[('COUNTER','nx_DefReady',EQ,1)]],[('SET_COUNTER',f'nx_DefFar{k}',1)]+run(*[f'Far {k} {s}' for s in steps],'Far Tie '+str(k)),oneshot=True,hard_only=True) for k in STARTS],
          *[sub(f'Far {k} {s}',[[apart(k,GE,s)]],[('COUNTER_MATH_VALUE',f'nx_DefFar{k}',ADD,3)]) for k in STARTS for s in steps],
          *[sub(f'Far Tie {k}',[[('COUNTER','nx_Me',EQ,x)] for x in(1,3,5,7)],[('COUNTER_MATH_VALUE',f'nx_DefFar{k}',ADD,2)]) for k in STARTS],
          sub('Rank',[[('COUNTER',T_,GE,call),('COUNTER_COUNTER',W,GT,'nx_DefBest')],[('COUNTER_COUNTER',I,EQ,'nx_DefCall'),('COUNTER',T_,GE,low),('COUNTER_COUNTER',W,GT,'nx_DefBest')]],
              [('SET_COUNTER_TO_COUNTER','nx_DefBest',W),('SET_COUNTER_TO_COUNTER','nx_DefNew',I),('SET_COUNTER_TO_COUNTER','nx_DefNewThreat',T_)]),
          sub('Quiet',[[('COUNTER','nx_DefNew',EQ,0),('COUNTER','nx_DefCall',GE,1),('TIMER_EXPIRED','nx_DefOver')]],over),
          # another place needs them more: everybody is released first and called anew, or half of them would stay
          sub('Other',[[('COUNTER','nx_DefNew',GE,1),('COUNTER','nx_DefCall',GE,1),('COUNTER_COUNTER','nx_DefNew',NE,'nx_DefCall')]],[*over,('SET_MILLISECOND_TIMER','nx_DefPause',5.0)]),
          sub('New',[[('COUNTER','nx_DefNew',GE,1),('COUNTER','nx_DefCall',EQ,0),('TIMER_EXPIRED','nx_DefPause')]],[('SET_COUNTER_TO_COUNTER','nx_DefCall','nx_DefNew'),('SET_COUNTER','nx_DefWant',4),('SET_FLAG','nx_DefOn',1),('INCREMENT_COUNTER',1,'nx_DefCalls'),('SET_MILLISECOND_TIMER','nx_DefWaveIn',1.0)]+run(*[f'Base {k}' for k in STARTS])),
          sub('Still',[[('COUNTER','nx_DefNew',GE,1),('COUNTER_COUNTER','nx_DefNew',EQ,'nx_DefCall')]],[('SET_MILLISECOND_TIMER','nx_DefOver',8.0)]),
          # a player's base, not an outpost, is worth more than a few teams; under siege it stops the next push until it is over
          *[sub(f'Base {k}',[[('COUNTER','nx_DefCall',EQ,k),('PLAYER_HAS_OBJECT_COMPARISON',f'Player_{k}',GE,1,'Factory_Buildings')]],[('SET_FLAG','nx_DefBase',1),('SET_COUNTER','nx_DefWant',8)]) for k in STARTS],
          sub('Siege',[[('FLAG','nx_DefBase',1),('COUNTER','nx_DefNewThreat',GE,siege),('COUNTER_COUNTER','nx_DefNew',EQ,'nx_DefCall')]],
              [('SET_FLAG','nx_DefSiege',1),('SET_COUNTER','nx_DefWant',99),('INCREMENT_COUNTER',1,'nx_DefSieges'),('SET_MILLISECOND_TIMER','nx_Regroup',float(hold)),('SET_MILLISECOND_TIMER','nx_AllyJoin',float(hold))]),
          # who comes later than the first answer waits for the next `wave`, or they would arrive and die one by one; at home everybody fights at once
          sub('Wave In',[[('TIMER_EXPIRED','nx_DefWaveIn')],[('COUNTER_COUNTER','nx_DefCall',EQ,'nx_Me')]],[('SET_FLAG','nx_DefWave',1),('SET_MILLISECOND_TIMER','nx_DefWaveIn',float(wave)),('SET_MILLISECOND_TIMER','nx_DefWaveOut',6.0)]),
          sub('Wave Out',[[('TIMER_EXPIRED','nx_DefWaveOut')]],[('SET_FLAG','nx_DefWave',0)]),
          sub('Claim',[[('COUNTER','nx_DefClaimed',EQ,0),('COUNTER_COUNTER','nx_DefCall',NE,'nx_Me')]],[('SET_COUNTER','nx_DefClaimed',1)]+run(*[f'Claim {k}' for k in STARTS])),
          *[sub(f'Claim {k}',[[('COUNTER','nx_DefCall',EQ,k)]],[c.mark(f'NXDefClaim{k}','NXDef Claims',95)]) for k in STARTS])
def orders(c):
    D=c.lib('ai_defend_execution');state=lambda s:('TEAM_SET_STATE',T,s);is_=('TEAM_STATE_IS',T,DEFENDING);on,off=('FLAG','nx_DefOn',1),('FLAG','nx_DefOn',0)
    free=[('TEAM_STATE_IS_NOT',T,s) for s in(DEFENDING,'AI_RETREATING')];foes=lambda cmp,n,r:('TEAM_THREAT_LEVEL',T,cmp,float(n),float(r));there=lambda v:('TEAM_SET_CUSTOM_STATE',T,THERE,v)
    go=[state(DEFENDING),*[('TEAM_SET_CUSTOM_STATE',T,x,0) for x in('AI_PATROLLING','AI_PATROLLING_HUNT','AI_ASSAULTING',THERE)],('TEAM_CHANGE_OBJECT_STATUS',T,'HUNT_WHEN_IDLE',0),('TEAM_SET_ATTITUDE',T,2),
        ('INCREMENT_COUNTER',1,'nx_DefSent'),*run('Claim','Go')]
    hook=lambda n,when,do,every=0:D.make(f'NXDef {n}',when,do,sub=True,every=every)
    walk(c,'Go','nx_DefCall',there(1),('TEAM_GUARD',T))
    D.add(hook('Answer',[[on,('FLAG','nx_DefWave',1),('COUNTER','nx_DefWant',GE,1),*free,('TEAM_STATE_IS_NOT',T,'AI_ATTACKING'),foes(LT,8,300)]],[('DECREMENT_COUNTER',1,'nx_DefWant'),('INCREMENT_COUNTER',1,'nx_DefAnswers')]+go,2),
          # what is left of an earlier push has no goal of its own and comes for any attack on a base
          *[hook(n,[[('FLAG',flag,1),*free,foes(LT,5,600)]],[('INCREMENT_COUNTER',1,'nx_DefTurned'),('TEAM_SET_CUSTOM_STATE',T,'AI_ADVANCING',1)]+go,2) for n,flag in(('Turn','nx_DefSiege'),('Turn Hunters','nx_DefBase'))],
          # the middle of a base sees only part of it, so they look for the enemy
          hook('Fight',[[is_,on,foes(GE,3,700)]],[('TEAM_HUNT',T)],8),
          hook('Hold',[[is_,on,('TEAM_HAS_CUSTOM_STATE',T,THERE),foes(LT,3,700)]],[there(0),*run('Go')],6),
          hook('Home',ALWAYS,[(MOVE,T,'BaseDefenseNode5',ME),('TEAM_GUARD',T)]),
          hook('Over Army',[[is_,off]],[state('AI_DEFENDING'),('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',T,'NXDef Home')],1),
          hook('Over Hunters',[[is_,off]],[state('AI_DEFENDING'),('TEAM_MERGE_INTO_TEAM',T,WAITING),('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',WAITING,'b_AIAttack - Patrol Combat Areas')],1),
          # a hero goes with the troops from home; with a push that turns back he is anyway
          hook('Hero',[[on,('COUNTER','nx_DefSent',GE,1),free[1],('DISTANCE_BETWEEN_TEAM',T,WAITING,LT,2600.0)]],[('TEAM_GUARD_TEAM',T,WAITING),('TEAM_SET_CUSTOM_STATE',T,'NXH_OUT',1)],5))
    A=c.lib('ai_attack_execution');pulse=need(A,'b_AIAttack - Hunt Pulsing 30s')       # the hunt team is told to hunt on every 30 s
    for g in groups(pulse):g.kids.append(A._leaf('Condition',('TEAM_STATE_IS_NOT',T,DEFENDING)))
    for f in FAC:                              # combos sends its standing team back to its waiting place whenever a new pair joins it
        m=c.faction(f)
        for g in groups(need(m,f'NX Combine Patrol {f}')):g.kids.append(m._leaf('Condition',('TEAM_STATE_IS_NOT',WAITING,DEFENDING)))
    over=set();n=dict(waiting=0,army=0,heroes=0)
    for lib in(A,*[m for f in FAC for m in(c.faction(f),c.SK[f])]):
        ts=lib.teams()
        for d in ts:
            name=d['teamName'][1];h=[x for i in range(32) if (x:=d.get(f'teamGenericScriptHook{i}',(3,''))[1])];create=d.get('teamOnCreateScript',(3,''))[1]
            if NOT.search(name):continue
            if name.startswith('AI Attack'):h+=['NXDef Fight','NXDef Hold']+(['NXDef Turn Hunters','NXDef Over Hunters'] if name==HUNTERS else ['NXDef Turn','NXDef Over Army']);n['army']+=1
            elif 'NXH Wait' in h:
                if len(h)==32:h.remove('b_Defense - Call for AntiArtillery')
                h.append('NXDef Hero');n['heroes']+=1                                  # last: of the orders given in one frame the last counts
            elif name=='NX Troll Band' or any(re.match('b_AIAttack - Join Attack',x) for x in h):
                back='be_Defend Base Defense Node 5' if name=='NX Troll Band' else create;over.add(back)
                h=[x for x in h if x not in OLD]+['NXDef Answer','NXDef Fight','NXDef Hold',f'NXDef Over {back}'];n['waiting']+=1
            else:continue
            if len(h)>32:raise ValueError(f'{name}: {len(h)} hooks')
            for i in range(32):d.pop(f'teamGenericScriptHook{i}',None)
            for i,x in enumerate(h):d[f'teamGenericScriptHook{i}']=(3,x)
        lib.set_teams(ts)
    # back to what the team was made to do
    D.add(*[hook(f'Over {x}',[[is_,off]],[state('AI_DEFENDING'),('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',T,x) if x.startswith('be_') else ('CALL_SUBROUTINE',x)],1) for x in sorted(over)])
    c.say('teams that defend:',n)
def apply(c,call=24,siege=40,low=8,reach=3800,crowd=90,hold=20,wide=800,wave=45,own=25):
    if c.has('help'):raise ValueError('defend replaces help: leave help out')
    markers(c);look(c,call,siege,low,reach,(1500,2500,3500),crowd,hold,float(wide),wave,own);orders(c)

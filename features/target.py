from core import *
DOC='the team agrees on one enemy player and every attack route goes to it'
ORDER=70
# Players are named Player_<start position>. The engine's "current enemy" for an AI rotates through its enemies every
# few seconds; each AI leaves one marker per enemy it has been given, and every AI on the team takes the
# lowest-numbered marked enemy that still has production buildings. nx_Dest is where the next launch goes:
# 0 nearest enemy (stock), 1-8 that enemy, 11-18 help the ally at that start position.
ROUTES=[f'be_Attack {r}{k}' for k in('',' - Artillery',' - Hero') for r in('Center','Flank','Backdoor')]
MOVE='TEAM_MOVE_TO_NEAREST_OBJECT_OF_TYPE_OWNED_BY_PLAYER'
def apply(c):
    DEST=[0,*range(1,9),*(range(11,19) if c.has('help') else ())]
    A=c.lib('ai_attack_execution');n=0
    for s in A.scripts():                  # the scripts that start a route now ask where to go
        for i,k in enumerate(s.kids):
            if k.name!='ScriptAction':continue
            name,ps=read(A,k)
            if name=='TEAM_EXECUTE_SEQUENTIAL_SCRIPT' and ps[1] in ROUTES:
                s.kids[i:i+1]=leafs(A,'ScriptAction',[('CALL_SUBROUTINE',f'NX {ps[1]} >{d}') for d in DEST]);n+=1;break
    c.say('route starters made destination-aware:',n)
    for f,m in c.SK.items():
        def source(name):
            for lib in(m,c.faction(f),A):
                s=lib.find(name)
                if s is not None:return lib.actions(s)
            raise KeyError(name)
        to=lambda acts,p:[(a[0],a[1],a[2],p) if a[0]==MOVE else a for a in acts]
        new=[]
        for R in ROUTES:
            acts=source(R)
            if not any(a[0]==MOVE and a[3]==EN for a in acts):raise ValueError(f'{f} {R}: no move toward the enemy')
            for d in DEST:
                run=R if d==0 else f'{R} @{d}' if d<10 else f'NX Help @{d-10}'
                new.append(m.make(f'NX {R} >{d}',[[('COUNTER','nx_Dest',EQ,d)]],[('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',T,run)],sub=True))
                if 0<d<10:new.append(m.make(f'{R} @{d}',ALWAYS,to(acts,f'Player_{d}'),sub=True))
        if c.has('help'):
            acts=source('be_Attack Center');mv=[i for i,a in enumerate(acts) if a[0]==MOVE]
            for p in range(1,9):           # the ally's base instead of the three approach points
                new.append(m.make(f'NX Help @{p}',ALWAYS,[a for i,a in enumerate(acts) if i not in mv[1:]][:mv[0]]+[(MOVE,T,'BaseDefenseNode5',f'Player_{p}')]+acts[mv[-1]+1:],sub=True))
        for p in range(1,9):
            new+=[m.make(f'NX - I Am {p}',[[('START_POSITION_IS',ME,p)]],[('SET_COUNTER','nx_Me',p)],oneshot=True,hard_only=True),
                  m.make(f'NX - Enemy Is {p}',[[('NAMED_OWNED_BY_PLAYER','NX Enemy Base',f'Player_{p}')]],[('SET_COUNTER','nx_MyEnemy',p)],sub=True),
                  # the engine's enemy changes over a game, so names are kept: the team's list of known enemies only grows
                  m.make(f'NX - Name {p}',[[('COUNTER','nx_MyEnemy',EQ,p),('PLAYER_HAS_OBJECT_COMPARISON',ME,EQ,0,f'NXTarget{p}')]],
                         [c.mark(f'NXTarget{p}','NX Target Marker',70)],sub=True),
                  m.make(f'NX - Pick {p}',[[('PLAYER_HAS_OBJECT_COMPARISON',ALL,GE,1,f'NXTarget{p}'),('PLAYER_HAS_OBJECT_COMPARISON',f'Player_{p}',GE,1,'Factory_Buildings')]],
                         [('SET_COUNTER','nx_Pick',p)],sub=True)]
        new+=[m.make('NX - Team Target',[ON],[('FIND_HOME_BASE_OF_PLAYER',"<This Player's Enemy>",'NX Enemy Base',1)]
                     +[('CALL_SUBROUTINE',f'NX - Enemy Is {p}') for p in range(1,9)]+[('CALL_SUBROUTINE',f'NX - Name {p}') for p in range(1,9)]
                     +[('SET_COUNTER','nx_Pick',0)]+[('CALL_SUBROUTINE',f'NX - Pick {p}') for p in range(8,0,-1)]   # 8 down to 1: the lowest wins
                     +[('SET_COUNTER_TO_COUNTER','nx_Team','nx_Pick')],every=5,hard_only=True),
              m.make('NX - Dest Init',ALWAYS,[('SET_MILLISECOND_TIMER','nx_HelpHold',1.0)],oneshot=True,hard_only=True),
              m.make('NX - Dest',[[('TIMER_EXPIRED','nx_HelpHold')]],[('SET_COUNTER_TO_COUNTER','nx_Dest','nx_Team')],every=2,hard_only=True)]
        m.add(*new)

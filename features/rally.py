from core import *
import re
DOC='a push waits at the target\'s outer approach point until `wait` seconds after the launch, so allies who launched together go in together'
ORDER=72
NEEDS=('target','mass','allies')
# Allies launch within a second of each other but the nearer one reaches the enemy base first and fights alone
# (Anorien, champion against itself: Mordor 35-55 s after the launch, its Isengard ally 75-95 s). The wait is a
# per-player countdown started by the launch; a team that arrives late does not wait at all.
STEPS=(64,32,16,8,4,2,1)
def apply(c,wait=80):
    wait=int(wait)
    if not 0<wait<=sum(STEPS):raise ValueError(wait)
    for f,m in c.SK.items():
        routes=[s for s in m.scripts() if re.fullmatch(r'be_Attack .+ @\d',s.label())]
        if len(routes)!=72:raise ValueError(f'{f}: expected 9 routes to 8 players, found {len(routes)}')
        for s in routes:
            acts=m.actions(s);i=next(i for i,a in enumerate(acts) if a[0]=='TEAM_MOVE_TO_NEAREST_OBJECT_OF_TYPE_OWNED_BY_PLAYER')
            # idle, not guard: a sequential script only goes on to its next action once the team is idle again
            acts[i+1:i+1]=[('CALL_SUBROUTINE',f'NX Rally Wait {k}') for k in STEPS]
            m.replace(s.label(),m.make(s.label(),ALWAYS,acts,sub=True))
        for name in('a_Launch - Launch Attack - Hard','a_Launch - Launch Attack - Hard Tech 2','NX - Join Ally Push'):
            need(m,name).kids+=leafs(m,'ScriptAction',[('SET_COUNTER','nx_RallyLeft',wait)])
        m.add(m.make('NX - Rally Tick',[[('COUNTER','nx_RallyLeft',GE,1)]],[('COUNTER_MATH_VALUE','nx_RallyLeft',SUB,1)],every=1,hard_only=True),
              *[m.make(f'NX Rally Wait {k}',[[('COUNTER','nx_RallyLeft',GE,k)]],[('TEAM_IDLE_FOR_SECONDS',T,k)],sub=True) for k in STEPS])

from core import *
DOC='send the next push to an ally whose base is under attack'
ORDER=80
NEEDS=('target',)
def apply(c,threat=25.0,radius=900.0,cooldown=75.0):
    for f,m in c.SK.items():
        ev=[c.mark('NXEvHelp','NX Events',90)] if c.trace else []
        m.add(m.make('NX - Help Init',ALWAYS,[('SET_MILLISECOND_TIMER','nx_HelpCall',120.0),('SET_MILLISECOND_TIMER','nx_HelpAnswer',120.0)],oneshot=True,hard_only=True),
              m.make('NX - Call Help',[ON+[('UNIT_THREAT_LEVEL','AI_BASE',GE,float(threat),float(radius)),('TIMER_EXPIRED','nx_HelpCall')]],
                     [('CALL_SUBROUTINE',f'NX - Call Help {p}') for p in range(1,9)]+[('SET_MILLISECOND_TIMER','nx_HelpCall',60.0),('SET_MILLISECOND_TIMER','nx_HelpOff',20.0),('ENABLE_SCRIPT','NX - Help Off')],every=5,hard_only=True),
              *[m.make(f'NX - Call Help {p}',[[('COUNTER','nx_Me',EQ,p)]],[c.mark(f'NXHelp{p}','NX Help Marker',80)],sub=True) for p in range(1,9)],
              m.make('NX - Help Off',[[('TIMER_EXPIRED','nx_HelpOff')]],[('TEAM_DELETE','NX Help Marker')],oneshot=True,active=False,hard_only=True),
              # only when my own base is quiet; the launch itself is the stock one, pointed at the ally for 8 s
              m.make('NX - Answer Help',[ON+[('FLAG','AI_Attack_On',1),('TIMER_EXPIRED','nx_HelpAnswer'),('UNIT_THREAT_LEVEL','AI_BASE',LT,10.0,900.0)]],
                     [('SET_COUNTER','nx_HelpAt',0)]+[('CALL_SUBROUTINE',f'NX - See Help {p}') for p in range(1,9)]+[('CALL_SUBROUTINE','NX - Go Help')],every=3,hard_only=True),
              *[m.make(f'NX - See Help {p}',[[('PLAYER_HAS_OBJECT_COMPARISON',AL,GE,1,f'NXHelp{p}')]],[('SET_COUNTER','nx_HelpAt',p)],sub=True) for p in range(1,9)],
              m.make('NX - Go Help',[[('COUNTER','nx_HelpAt',GE,1)]],
                     [('SET_COUNTER_TO_COUNTER','nx_Dest','nx_HelpAt'),('COUNTER_MATH_VALUE','nx_Dest',ADD,10),('SET_MILLISECOND_TIMER','nx_HelpHold',8.0),
                      ('CALL_SUBROUTINE','Launch Attack '),('SET_MILLISECOND_TIMER','nx_HelpAnswer',float(cooldown))]
                     +([('SET_MILLISECOND_TIMER','nx_Regroup',60.0)] if c.has('mass') else [])+ev,sub=True))

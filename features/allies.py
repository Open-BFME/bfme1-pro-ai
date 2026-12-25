from core import *
DOC='join an ally\'s push: a launching AI shows a marker, allies that see it launch too'
ORDER=60
NEEDS=('mass',)
def apply(c,regroup=100.0,cooldown=90.0):
    for f,m in c.SK.items():
        m.add(m.make('NX - Signal Off',[[('TIMER_EXPIRED','nx_SignalOff')]],[('TEAM_DELETE','NX Push Signal')],oneshot=True,active=False,hard_only=True),
              m.make('NX - Join Ally Push',[ON+[('FLAG','AI_Attack_On',1),('PLAYER_HAS_OBJECT_COMPARISON',AL,GE,1,'NXPushSignal'),('TIMER_EXPIRED','nx_AllyJoin')]],
                     [('CALL_SUBROUTINE','Launch Attack '),('SET_MILLISECOND_TIMER','nx_Regroup',float(regroup)),('SET_MILLISECOND_TIMER','nx_AllyJoin',float(cooldown)),
                      c.mark('NXJoinSignal','NX Join Signal',60),('SET_MILLISECOND_TIMER','nx_JoinOff',10.0),('ENABLE_SCRIPT','NX - Join Off')],every=2,hard_only=True),
              m.make('NX - Join Off',[[('TIMER_EXPIRED','nx_JoinOff')]],[('TEAM_DELETE','NX Join Signal')],oneshot=True,active=False,hard_only=True),
              m.make('NX - Ally Join Init',ALWAYS,[('SET_MILLISECOND_TIMER','nx_AllyJoin',150.0)],oneshot=True,hard_only=True))

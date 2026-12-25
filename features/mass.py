from core import *
DOC='one push, then a `regroup` second pause (stock Hard relaunches every 5 s)'
ORDER=50
def apply(c,regroup=100.0,first=150.0,points=60):
    for f,m in c.SK.items():
        launch=[('CALL_SUBROUTINE','Launch Attack '),('SET_MILLISECOND_TIMER','nx_Regroup',float(regroup))]
        if c.has('allies'):launch+=[('SET_MILLISECOND_TIMER','nx_SignalOff',15.0),c.mark('NXPushSignal','NX Push Signal',50),('ENABLE_SCRIPT','NX - Signal Off')]
        gate=ON+[('FLAG','AI_Attack_On',1),('TIMER_EXPIRED','nx_Regroup')]
        m.add(m.make('NX - Regroup Init',ALWAYS,[('SET_MILLISECOND_TIMER','nx_Regroup',float(first))],oneshot=True,hard_only=True))
        for n in('a_Launch - Launch Attack - Hard','a_Launch - Launch Attack - Hard Tech 2'):
            m.replace(n,m.make(n,[gate+[('COUNTER','g_Attack_Command_Point_Available',LE,points)],
                gate+[('COUNTER_COUNTER','g_Attack_Urgency',GE,'g_ATTACK_LAUNCH')]],launch,every=5,hard_only=True,active=n.endswith('Hard')))

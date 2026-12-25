from core import *
DOC='counter nx_RallyLeft: `wait` seconds from a launch down to 0, for features that need to know that an army is just leaving'
ORDER=72
NEEDS=('target','mass','allies')
def apply(c,wait=80):
    wait=int(wait)
    for f,m in c.SK.items():
        for name in('a_Launch - Launch Attack - Hard','a_Launch - Launch Attack - Hard Tech 2','NX - Join Ally Push'):
            need(m,name).kids+=leafs(m,'ScriptAction',[('SET_COUNTER','nx_RallyLeft',wait)])
        m.add(m.make('NX - Rally Tick',[[('COUNTER','nx_RallyLeft',GE,1)]],[('COUNTER_MATH_VALUE','nx_RallyLeft',SUB,1)],every=1,hard_only=True))

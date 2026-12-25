from core import *
DOC='divide enemy unit counts by the number of enemy players (thresholds were written for one opponent)'
ORDER=100
def apply(c):
    # Every start base carries one BaseDefenseNode5 marker, which is how enemy players are counted.
    O=c.lib('ai_opposition');s=need(O,'g_Update - Opposition')
    counters=[a[3] for a in O.actions(s) if a[0]=='SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER']
    if len(counters)<8:raise ValueError(counters)
    s.kids+=leafs(O,'ScriptAction',[('COUNTER_MATH_COUNTER',x,DIV,'nx_Enemies') for x in counters])
    O.add(O.make('NX - Enemy Count Init',ALWAYS,[('SET_COUNTER','nx_Enemies',1)],oneshot=True),
          O.make('NX - Enemy Count',[ON],[('SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER','BaseDefenseNode5',EN,'nx_EnemiesSeen'),('CALL_SUBROUTINE','NX - Enemy Count Apply')],every=20),
          O.make('NX - Enemy Count Apply',[[('COUNTER','nx_EnemiesSeen',GE,1)]],[('SET_COUNTER_TO_COUNTER','nx_Enemies','nx_EnemiesSeen')],sub=True))

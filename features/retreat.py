from core import *
DOC='a hurt team in a fight goes home, waits `guard` seconds, then hunts again'
ORDER=110
def apply(c,health=50,threat=25.0,radius=350.0,guard=40,probe=0):
    A=c.lib('ai_attack_execution');name="b_AIAttack - Retreat if can't path to attacker";seq="be_AIAttack - Retreat if can't path to attacker"
    stuck=('TEAM_IS_ATTACKED_AND_CANNOT_RETALIATE_ALL',T)
    if A.actions(need(A,name))!=[('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',T,seq)]:raise ValueError('stock retreat hook changed')
    ev=[c.mark('NXEvRetreat','NX Events',90)] if c.trace else []
    # Teams are limited to 16 hooks, so the new rule rides on the stock retreat hook. <This Team> is only known to the
    # conditions of the hook script itself, not to subroutines it calls, so the rule cannot live in a subroutine.
    losing=[('EVAL_TEAM_HEALTH',T,LE,health),('TEAM_THREAT_LEVEL',T,GE,float(threat),float(radius)),('TEAM_STATE_IS_NOT',T,'AI_RETREATING')]
    do=[('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',T,'NX Retreat')]+ev
    if probe:                              # calibration: count how often the rule would fire, do nothing
        losing=losing[:2];do=[('COUNTER_MATH_VALUE','nx_dbgFired',ADD,1)]
    A.replace(name,A.make(name,[[stuck],losing],do,sub=True,every=2))
    A.add(A.make('NX Retreat',ALWAYS,[('TEAM_SET_STATE',T,'AI_RETREATING'),('TEAM_CHANGE_OBJECT_STATUS',T,'HUNT_WHEN_IDLE',0),('TEAM_SET_ATTITUDE',T,-3),
                 ('TEAM_MOVE_TO_NEAREST_OBJECT_OF_TYPE_OWNED_BY_PLAYER',T,'Tactical_Markers',ME),('TEAM_SET_ATTITUDE',T,2),('TEAM_GUARD_FOR_SECONDS',T,guard),
                 ('TEAM_SET_STATE',T,'AI_ATTACKING'),('TEAM_CHANGE_OBJECT_STATUS',T,'HUNT_WHEN_IDLE',1)],sub=True))

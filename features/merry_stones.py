from core import *
DOC='Merry fights with stones: he stands and throws, steps back towards home when melee comes close, and throws again'
ORDER=175
NEEDS=('heroes_with_army','raids')
TEAM,MERRY,BUTTON='Hero - Team Merry','RohanMerry','Command_ToggleHobbitRockThrow'
def apply(c,close=110.0,reach=250.0,stand=2,step=2):
    e._signatures().setdefault(('Condition','UNIT_HAS_TOGGLED_WEAPON'),(4,180,[(11,'s'),(15,'s')],b''))     # template 180 in script_conditions.cpp
    R=c.faction('Rohan');free=('TEAM_STATE_IS_NOT',T,'AI_RETREATING');clock=lambda cmp,n:('COUNTER','nx_Merry',cmp,n)
    R.add(R.make('NX Merry Start',ALWAYS,[('SET_COUNTER','nx_Merry',0)],oneshot=True),
          # nx_Merry: seconds he has stood; negative while he steps back
          R.make('NX Merry Clock',[ON+[('PLAYER_HAS_OBJECT_COMPARISON',ME,GE,1,MERRY)]],[('COUNTER_MATH_VALUE','nx_Merry',ADD,1),('CALL_SUBROUTINE','NX Merry Stones')],every=1),
          R.make('NX Merry Stones',[[('UNIT_HAS_TOGGLED_WEAPON',ME,MERRY)]],[('NO_OP',)],els=[('SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER',MERRY,ME,'AI Base Team','NX_MERRY'),('NAMED_USE_COMMANDBUTTON_ABILITY','NX_MERRY',BUTTON),('INCREMENT_COUNTER',1,'nx_MerryArms')],sub=True),
          R.make('NX Merry Throw',[[free,clock(GE,0),clock(LE,1),('TEAM_THREAT_LEVEL',T,GE,1.0,float(reach))]],[('SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER',x,p,T,'NX_MERRY_FOE') for x,p in(('BaseDefenseNode5',ME),('NX Raid Army',EN),('NX Raid Army',"<This Player's Enemy>"))]+[('CALL_SUBROUTINE','NX Merry Aim'),('SET_COUNTER','nx_Merry',1)],sub=True,every=1),
          R.make('NX Merry Aim',[[('NAMED_OWNED_BY_PLAYER','NX_MERRY_FOE',ME)]],[('NO_OP',)],els=[('TEAM_ATTACK_NAMED',T,'NX_MERRY_FOE'),('INCREMENT_COUNTER',1,'nx_MerryThrows')],sub=True),
          R.make('NX Merry Idle',[[('TEAM_THREAT_LEVEL',T,LT,1.0,float(reach))]],[('SET_COUNTER','nx_Merry',0)],sub=True,every=1),
          R.make('NX Merry Step',[[free,clock(GE,stand+1),('TEAM_THREAT_LEVEL',T,GE,2.0,float(close))]],[('TEAM_MOVE_TO_NEAREST_OBJECT_OF_TYPE_OWNED_BY_PLAYER',T,'BaseDefenseNode5',ME),('SET_COUNTER','nx_Merry',-step),('INCREMENT_COUNTER',1,'nx_MerrySteps')],sub=True,every=1))
    ts=R.teams();d=next(d for d in ts if d['teamName'][1]==TEAM);n=0
    for t in ts:                           # EA draws the sword as soon as an enemy is near
        for i in range(32):
            if t.get(f'teamGenericScriptHook{i}',(3,''))[1].startswith('b_Hobbit - Use Switch') and 'RohanMerry' in str(t):t[f'teamGenericScriptHook{i}']=(3,'');n+=1
    if n<3:raise ValueError('EA\'s weapon hooks of the hobbits changed')
    for i in(2,3):
        if f'teamUnitType{i}' in d:d[f'teamUnitMinCount{i}']=d[f'teamUnitMaxCount{i}']=(1,0)          # peasants in his team would step back with him
    slots=[f'teamGenericScriptHook{i}' for i in range(32) if not d.get(f'teamGenericScriptHook{i}',(3,''))[1]]
    for s,x in zip(slots,('NX Merry Idle','NX Merry Throw','NX Merry Step')):d[s]=(3,x)
    R.set_teams(ts)

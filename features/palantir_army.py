from core import *
DOC='Isengard casts Palantir on its own attack team when it closes in on an enemy (or marches, once the power has waited `patience` seconds), not on an enemy building'
ORDER=172
NEEDS=('raids','isengard')               # raids: the list of all battalions, and the warg teams
P='SpellBookPalantirVision';STOCK='b_Spell - Palantir Vision - When Ready';HOOK='NX Palantir'
def apply(c,close=250.0,far=700.0,patience=45):
    S=c.lib('ai_spell_execution');m=c.faction('Isengard');ready=('SKIRMISH_SPECIAL_POWER_READY',ME,P);base=ON+[('FLAG','AI_Spells_On',1),ready]
    if edit_actions(S,lambda n,p:('CALL_SUBROUTINE','NX Palantir Wait') if n=='CALL_SUBROUTINE' and p[0]==STOCK else None)!=1:raise ValueError(STOCK)
    S.add(S.make('NX Palantir Wait',[[ready]],[('COUNTER_MATH_VALUE','nx_WaitPalantir',ADD,10)],els=[('SET_COUNTER','nx_WaitPalantir',0)],sub=True))      # called every 10 s
    going=[('TEAM_THREAT_LEVEL',T,LT,3.0,float(close)),('TEAM_HAS_CUSTOM_STATE',T,'AI_ADVANCING')]
    # on the battalion nearest the team's middle, because the middle of a marching team can be empty ground
    S.add(S.make(HOOK,[base+going+[('TEAM_THREAT_LEVEL',T,GE,8.0,float(far))],base+going+[('COUNTER','nx_WaitPalantir',GE,patience)]],
                 [('FIRE_SPECIAL_POWER_ON_NEAREST_OBJECTTYPE_BY_PLAYER',ME,P,'NX Raid Army',T,ME),('SET_COUNTER','nx_WaitPalantir',0),('INCREMENT_COUNTER',1,'nx_Palantir')],sub=True,every=1))
    PACK='NX Palantir Pack'                   # and on wargs that chase something
    S.add(S.make(PACK,[base+[('TEAM_STATE_IS',T,'AI_ATTACKING'),('TEAM_THREAT_LEVEL',T,GE,3.0,350.0),('TEAM_THREAT_LEVEL',T,LT,1.0,90.0)]],[('FIRE_SPECIAL_POWER_ON_TEAM',ME,P,T),('SET_COUNTER','nx_WaitPalantir',0),('INCREMENT_COUNTER',1,'nx_PalantirPack')],sub=True,every=1))
    ts=m.teams();n=0
    for d in ts:
        if d['teamName'][1]=='NX Raid Team 1':d[next(f'teamGenericScriptHook{i}' for i in range(32) if not d.get(f'teamGenericScriptHook{i}',(3,''))[1])]=(3,PACK)
        if not d['teamName'][1].startswith('AI Attack Weakpoint - ') or d['teamName'][1].endswith(('Over Wall Team','Artillery')):continue
        free=[f'teamGenericScriptHook{i}' for i in range(32) if not d.get(f'teamGenericScriptHook{i}',(3,''))[1]]
        d[free[0]]=(3,HOOK);n+=1
    if n!=3:raise ValueError(n)
    m.set_teams(ts)

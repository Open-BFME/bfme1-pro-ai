from core import *
import re
DOC='hero teams guard the army group instead of attacking, patrolling and answering alerts on their own; a hurt hero goes home until healed'
ORDER=140
NEEDS=('rally',)                     # its countdown nx_RallyLeft (80 at each launch) says that an army is just leaving
# where the army can be, least wanted first: of the groups near the hero the last one wins, so archers come before infantry
HOSTS=['AI Attack NonWeakpoint - Cavalry','AI Attack Weakpoint - Cavalry','AI Attack NonWeakpoint - Infantry','AI Attack Hunt Team','AI Attack Weakpoint - Infantry','AI Attack Weakpoint - Archers']
# hero level at which the leadership aura starts (experiencelevels.ini and the hero inis)
UNLOCK={'GondorBoromir':4,'GondorFaramir':5,'GondorGandalf':4,'GondorAragornMP':4,'RohanTheoden':1,'RohanEomer':4,'IsengardLurtz':5,'IsengardSaruman':1,'IsengardSharku':3,'MordorGothmogMultiplayer':4}
SOLO=re.compile(r'b_AIAttack - (Center|Flank|Backdoor) - Hero|b_AIAttack - (Respond to Being Attacked|Resume Patrolling|Hunt Pulsing|Retreat if).*|b_Attack - React to Being Attacked.*|'
                r'b_Defense - (Respond to|Team |Disband).*|b_\w+ - (Retreat to Combat Area|Gather Rohirrim.*)')
HERO=re.compile(r'(Gondor(Boromir|Faramir|Gandalf|AragornMP)|Rohan(Theoden|Eomer|Eowyn|Gimli|Legolas|Merry|Pippin)|Isengard(Lurtz|Saruman|Sharku)|Mordor(GothmogMultiplayer|WitchKingOnFellBeast))')
def hooks32(d):return [x for i in range(32) if (x:=d.get(f'teamGenericScriptHook{i}',(3,''))[1])]
def apply(c,hurt=70,healed=85,size=2,huge=8,near=1200,march=2000,wings=4000,leave=60,foes=30,every=5,solo=1,hold=3):
    H=c.lib('lib_hero_behaviors')
    refs={a[1]:a[4] for s in H.scripts() for a in H.actions(s) if a[0]=='SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER' and HERO.fullmatch(a[1])}   # hero type -> its unit reference
    free=('TEAM_STATE_IS_NOT',T,'AI_RETREATING')
    # He guards the group, not one battalion of it: an order that waits while he is busy crashes the game (null object in
    # privateGuardObject, exe 0x00679407) when the guarded object has died by the time it runs.
    KINDS={'troops':near,'wings':wings}       # how far away an army may be
    H.add(H.make('NXH Muster',ALWAYS,[('TEAM_STOP',T),('TEAM_CHANGE_OBJECT_STATUS',T,'HUNT_WHEN_IDLE',0),('TEAM_SET_STATE',T,'AI_DEFENDING'),('TEAM_SET_ATTITUDE',T,2),('TEAM_SET_CUSTOM_STATE',T,'NXH_OUT',1)],sub=True),
          H.make('NXH Go Home',ALWAYS,[('TEAM_MOVE_TO_NEAREST_OBJECT_OF_TYPE_OWNED_BY_PLAYER',T,'BaseDefenseNode5',ME),('TEAM_SET_ATTITUDE',T,2),('TEAM_SET_CUSTOM_STATE',T,'NXH_HOME',1)],sub=True),
          # these hooks fire in the same frame and the last order counts: wait at home, unless an army group is near
          H.make('NXH Wait',[[free,('TEAM_HAS_CUSTOM_STATE',T,'NXH_OUT')]],[('TEAM_MOVE_TO_NEAREST_OBJECT_OF_TYPE_OWNED_BY_PLAYER',T,'BaseDefenseNode5',ME),('TEAM_SET_CUSTOM_STATE',T,'NXH_OUT',0)],sub=True,every=every),
          *[H.make(f'NXH Join {k} {g}',[[('COUNTER',f'nx_hBig{k}',EQ,1),free,('DISTANCE_BETWEEN_TEAM',T,h,LT,float(far))],
                                              [('COUNTER',f'nx_hBig{k}',EQ,1),free,('COUNTER','nx_RallyLeft',GE,leave),('DISTANCE_BETWEEN_TEAM',T,h,LT,float(march))]],[('TEAM_GUARD_TEAM',T,h),('TEAM_SET_CUSTOM_STATE',T,'NXH_OUT',1)],sub=True,every=every)
            for k,h in enumerate(HOSTS) for g,far in KINDS.items()])
    # a few battalions against `foes` soldiers die with their hero; with a large group he stays
    H.add(H.make('NXH Outnumbered',[[('COUNTER','nx_hHuge',EQ,0),('TEAM_HAS_CUSTOM_STATE',T,'NXH_OUT'),('TEAM_THREAT_LEVEL',T,GE,float(foes),350.0),free]],[('CALL_SUBROUTINE','NXH Flee'),('COUNTER_MATH_VALUE','nx_hOutnumbered',ADD,1)],sub=True,every=1),
          # Passive before the sequence, not in it: each step waits until the team is idle, and a hero in a fight never is.
          # No TEAM_STOP_SEQUENTIAL_SCRIPT here: after it the engine has forgotten <This Team> for the rest of the script.
          H.make('NXH Flee',ALWAYS,[('TEAM_SET_STATE',T,'AI_RETREATING'),('TEAM_SET_CUSTOM_STATE',T,'NXH_HOME',0),('TEAM_SET_ATTITUDE',T,-3),('TEAM_EXECUTE_SEQUENTIAL_SCRIPT',T,'NXH Go Home')],sub=True))
    for typ in('MordorWitchKingOnFellBeast','MordorGothmogMultiplayer','IsengardSharku'):      # EA has no unit reference for these
        refs[typ]=f'NXH {typ}'
        H.add(H.make(f'NXH Ref {typ}',ALWAYS,[('SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER',typ,ME,T,refs[typ])],sub=True,every=10))
    # `Healed` ends with TEAM_STOP_SEQUENTIAL_SCRIPT (last, see above): a leftover step of `Go Home` would call off the next retreat
    for typ,ref in refs.items():
        H.add(H.make(f'NXH Hurt {typ}',[[('UNIT_HEALTH',ref,LE,hurt),free]],[('CALL_SUBROUTINE','NXH Flee'),('COUNTER_MATH_VALUE','nx_hHurt',ADD,1)],sub=True,every=1),
              H.make(f'NXH Healed {typ}',[[('UNIT_HEALTH',ref,GE,healed),('TEAM_STATE_IS',T,'AI_RETREATING'),x] for x in(('TEAM_THREAT_LEVEL',T,LT,5.0,600.0),('TEAM_HAS_CUSTOM_STATE',T,'NXH_HOME'))],[('TEAM_SET_ATTITUDE',T,2),('TEAM_SET_STATE',T,'AI_DEFENDING'),('COUNTER_MATH_VALUE','nx_hHealed',ADD,1),('TEAM_STOP_SEQUENTIAL_SCRIPT',T)],sub=True,every=2))
        # The engine does not pulse a leadership aura while the hero is attacking, so once he has one, and level `hold`, he only
        # hits back. Before that he fights beside the army for his levels.
        if hold and typ in UNLOCK:H.add(H.make(f'NXH Calm {typ}',[[('PLAYER_HAS_OBJECT_OF_VETERANCY',ME,typ,GE,max(hold,UNLOCK[typ])),free]],[('TEAM_SET_ATTITUDE',T,-1)],sub=True,every=every))
    for f,m in c.SK.items():
        m.add(m.make('NXH Not Huge',ALWAYS,[('SET_COUNTER','nx_hHuge',0)],every=2,hard_only=True),
              # despite its name this condition is true when the team has MORE than that many units of the kind
              *[m.make(f'NXH Big {k}',[[('TEAM_HAS_FEWER_THAN_X_UNITS_WITH_KINDOF',h,size-1,'HORDE')]],[('SET_COUNTER',f'nx_hBig{k}',1)],els=[('SET_COUNTER',f'nx_hBig{k}',0)],every=2,hard_only=True) for k,h in enumerate(HOSTS)],
              *[m.make(f'NXH Huge {k}',[[('TEAM_HAS_FEWER_THAN_X_UNITS_WITH_KINDOF',h,huge-1,'HORDE')]],[('SET_COUNTER','nx_hHuge',1)],every=2,hard_only=True) for k,h in enumerate(HOSTS)])
        for lib in(m,c.faction(f)):
            ts=lib.teams()
            for d in ts:
                units=[(i,d[f'teamUnitType{i}'][1]) for i in range(1,8) if d.get(f'teamUnitType{i}',(3,''))[1]];heroes=[u for i,u in units if HERO.fullmatch(u)]
                name=d['teamName'][1]
                if not heroes or not name.startswith(('Hero','Late Game')):continue
                known=[u for u in heroes if u in refs];g='wings' if 'MordorWitchKingOnFellBeast' in heroes else 'troops'
                h=[x for x in dict.fromkeys(hooks32(d)) if not SOLO.fullmatch(x)]+['NXH Wait']+[f'NXH Join {k} {g}' for k in range(len(HOSTS))]
                h+=['NXH Outnumbered']+[f'NXH Ref {u}' for u in known if refs[u].startswith('NXH')]+[f'NXH {w} {u}' for u in known for w in('Hurt','Healed')]+[f'NXH Calm {u}' for u in known if hold and u in UNLOCK]
                if len(h)>32:raise ValueError(f'{name}: {len(h)} hooks')
                for i in range(32):d.pop(f'teamGenericScriptHook{i}',None)
                for i,x in enumerate(h):d[f'teamGenericScriptHook{i}']=(3,x)
                d['teamOnCreateScript']=(3,'NXH Muster')
                # He is not held back until his battalions are built, and with `solo` he takes none from the army: they would wait
                # at home and retreat with him, and they are a fifth of Gondor's soldiers and a third of Rohan's.
                for i,u in units:
                    if u not in heroes:
                        d[f'teamUnitMinCount{i}']=(1,0)
                        if solo:d[f'teamUnitMaxCount{i}']=(1,0)
                c.say(f,name,'joins the army,',len(h),'hooks; retreat rule for',known or 'nobody')
            lib.set_teams(ts)

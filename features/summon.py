from core import *
DOC='every unit summon lands on the attacking team itself, once it is in a fight, where a human could place it (EA\'s own placement check) and `field` away from the centre of any player\'s base or outpost'
ORDER=40
POWER={'ElvenAllies':'b_Spell - Elven Allies - When Attacking','RangerAllies':'b_Spell - Ranger Allies - When Attacking','RohanAllies':'b_Spell - Rohan Allies - When Attacking',
       'EntAllies':'b_Spell - Ent Allies - When Attacking','ArmyoftheDead':'b_Spell - Army of the Dead - When Attacking','BalrogAlly':'b_Spell - Balrog - When Attacking'}
EAGLES='b_Spell - Eagle Allies - When Ready'
BASE=('Flag_All','Camp_Keeps')            # Camp_Flags and Castle_Flags alone lack the OutpostFlag, and a claimed outpost keeps it as its centre
ARMY=('Gondor_Units','Rohan_Units','Isengard_Units','Mordor_Units')
def distance_between_obj():
    """No shipped script uses this condition, so mapedit has no signature for it (engine: condition template 113)."""
    sig=e._signatures();ver,_,_,extra=sig['Condition','DISTANCE_BETWEEN_TEAM']
    sig['Condition','DISTANCE_BETWEEN_OBJ']=(ver,113,[(14,'s'),(14,'s'),(6,'i'),(1,'f')],extra)
def union(c,new,lists):
    O=c.lib('lib_object_lists');out=set()
    for l in lists:
        t={a[2] for s in O.scripts() for a in O.actions(s) if a[:2]==('OBJECTLIST_ADDOBJECTTYPE',l)}
        if not t:raise ValueError(f'no object list {l}')
        out|=t
    need(O,'g_Init - Hero Lists').kids+=[O._leaf('ScriptAction',('OBJECTLIST_ADDOBJECTTYPE',new,t)) for t in sorted(out)]
def apply(c,threat=20.0,radius=400.0,field=650.0):
    # field: castle walls stand 420 from the centre and the human check refuses 495, but it does not cover the Eagles and the Dead.
    # The distance is taken from the unit nearest the team's middle, where the summon lands: 550 let one land about 60 closer.
    S=c.lib('ai_spell_execution');distance_between_obj();union(c,'NX Base Centres',BASE);union(c,'NX Army',ARMY)
    held,here,near='NX summon held','NX_SUMMON_HERE','NX_SUMMON_BASE'
    sub=lambda name,when,do:S.add(S.make(name,[when],do,sub=True))
    # Held until proven clear: a missing reference makes a distance test false, and must not read as "far from every base".
    sub('NX summon - Clear',[('DISTANCE_BETWEEN_OBJ',here,here,LE,1.0)],[('SET_FLAG',held,0)])
    sub('NX summon - Veto',[('DISTANCE_BETWEEN_OBJ',here,near,LT,float(field))],[('SET_FLAG',held,1)])
    sub('NX summon - Count held',[('FLAG',held,1)],[('COUNTER_MATH_VALUE','nx_sumHeld',ADD,1)])
    # player by player, because the nearest-object actions stop at the first player of a group that owns such an object
    check=[('SET_FLAG',held,1),('SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER','NX Army',ME,T,here),('CALL_SUBROUTINE','NX summon - Clear')]
    for k in range(1,9):check+=[('SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER','NX Base Centres',f'Player_{k}',T,near),('CALL_SUBROUTINE','NX summon - Veto')]
    sub('NX summon - Check field',ALWAYS[0],check+[('CALL_SUBROUTINE','NX summon - Count held')])
    def rule(hook,power,after):
        p='SpellBook'+power;cast='NX summon - '+power
        sub(cast,[('FLAG',held,0)],[('FIRE_SPECIAL_POWER_ON_TEAM',ME,p,T)]+after+[('COUNTER_MATH_VALUE','nx_sum'+power,ADD,1)])
        # SKIRMISH_FIRE_SPECIAL_POWER_ON_TEAM asks ActionManager::canDoSpecialPowerAtLocation, the check behind a human's cursor
        return S.make(hook,[ON+[('FLAG','AI_Spells_On',1),('SKIRMISH_SPECIAL_POWER_READY',ME,p),('TEAM_SOME_HAVE_OBJECT_STATUS',T,'IS_ATTACKING'),
                                ('TEAM_THREAT_LEVEL',T,GE,float(threat),float(radius)),('SKIRMISH_FIRE_SPECIAL_POWER_ON_TEAM',ME,p,T)]],
                      [('CALL_SUBROUTINE','NX summon - Check field'),('CALL_SUBROUTINE',cast)],sub=True,every=2)
    for power,hook in POWER.items():
        old=S.actions(need(S,hook))
        if old[0]!=('FIRE_SPECIAL_POWER_ON_NEAREST_OBJECTTYPE',ME,'SpellBook'+power,'CombatAreas',T):raise ValueError(f'{hook}: {old[0]}')
        S.replace(hook,rule(hook,power,[a for a in old[1:] if a[0]!='PLAYER_HUNT']))      # stock sends the whole army hunting after a Balrog or the Dead
    old=S.actions(need(S,EAGLES));new='NX summon - Eagles hook'
    S.add(rule(new,'EagleAllies',old[1:]))
    if edit_actions(S,lambda n,p:() if n=='CALL_SUBROUTINE' and p[0]==EAGLES else None,only={'g_Spells - Run Good Spells {Non-Team-Specific}'})!=1:raise ValueError(EAGLES)
    g=c.faction('Gondor');ts=g.teams();n=0
    for d in ts:
        # stock: Gondor's team is "Army Of The Dead" but the recruit script asks for "Army of the Dead"
        if d['teamName'][1]=='Army Of The Dead':d['teamName']=(3,'Army of the Dead')
        slots=[f'teamGenericScriptHook{i}' for i in range(32)];used={d[s][1] for s in slots if s in d}
        if POWER['ArmyoftheDead'] in used:
            d[next(s for s in slots if not d.get(s,(3,''))[1])]=(3,new);n+=1
    if not n:raise ValueError('no Gondor attack team to give the Eagles')
    g.set_teams(ts);c.say('Eagles hook on',n,'Gondor attack teams')

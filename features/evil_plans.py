from core import *
DOC='each Evil AI follows one plan (counter nx_EvPlan) and changes it on what it sees of the enemy: Isengard 1 Uruk armour / 2 warg map control, Mordor 1 orc flood into a troll band / 2 Haradrim and Mumakil against cavalry'
ORDER=138                                 # before the hero, combo and build lanes' features (140-150), which rework the teams made here
NEEDS=('spend','openings','mass','scale','upgrades')     # saving goes through nx_Save; the Isengard opening is the two-Furnace one; nx_Enemies comes from scale
# Other features read: nx_EvPlan, nx_EvArch / nx_EvCav / nx_EvInf (enemy units per enemy player), nx_EvMine / nx_EvTheirs (economy plots).
def own(cmp,n,what):return ('PLAYER_HAS_OBJECT_COMPARISON',ME,cmp,n,what)
def money(n):return ('COUNTER','g_Economy_Current_Money',GE,n)
AFFORD=('COUNTER_COUNTER','g_Economy_Current_Money',GE,'g_ECON_MONEY_REQD_TO_BUILD_TEAM')      # spend turns this into the threshold that nx_Save raises
def plan(n):return ('COUNTER','nx_EvPlan',EQ,n)
def here(f):return ON+[('SKIRMISH_PLAYER_FACTION',ME,f)]
def bc(c,name,*alternatives):
    """A team production condition: any of the alternatives (lists of conditions). The engine itself checks the factory."""
    A=c.lib('ai_attack_execution')
    A.add(A.make(name,[ON+[('FLAG','AI_Attack_On',1),*alt] for alt in alternatives],[('NO_OP',)],sub=True))
    return name
def tune(c,f,name,cond=None,prio=None,most=None,libs=1,**more):
    n=0
    for m in(c.faction(f),c.SK[f]):
        ts=m.teams()
        for d in ts:
            if d['teamName'][1]!=name:continue
            n+=1
            if cond:d['teamProductionCondition']=(3,cond)
            if prio:d['teamProductionPriority']=(1,prio)
            if most:d['teamMaxInstances']=(1,most)
            d.update(more)
        m.set_teams(ts)
    if n!=libs:raise ValueError(f'{f} team {name}: found {n}, expected {libs}')
def rehook(c,f,name,drop,add=()):
    m=c.faction(f);ts=m.teams();ds=[d for d in ts if d['teamName'][1]==name]
    if len(ds)!=1:raise ValueError(f'{f} {name}: {len(ds)} teams')
    h=e.hooks(ds[0])
    if any(x not in h for x in drop):raise ValueError(f'{f} {name}: hooks changed {h}')
    e.set_hooks(ds[0],[x for x in h if x not in drop]+list(add));m.set_teams(ts)
def clone(c,f,like,name,unit,cond,prio,hooks,created=None):
    """A one-unit team like an existing one, with its own hooks."""
    m=c.faction(f);ts=m.teams();src=[d for d in ts if d['teamName'][1]==like]
    if len(src)!=1:raise ValueError(f'{f} {like}: {len(src)} teams')
    d={k:v for k,v in src[0].items() if not k.startswith(('teamUnit','teamGenericScriptHook'))}
    d.update(teamName=(3,name),teamUnitType1=(3,unit),teamUnitMinCount1=(1,1),teamUnitMaxCount1=(1,1),teamMaxInstances=(1,1),
             teamProductionPriority=(1,prio),teamProductionCondition=(3,cond),teamIsAIRecruitable=(0,0),teamInitialIdleSeconds=(1,0))
    if created:d['teamOnCreateScript']=(3,created)
    e.set_hooks(d,hooks);m.set_teams(ts+[d])
def place(c,f,what,price,*when,every=5,wait=60.0):
    """Build `what` whenever `when` holds, then nothing more of it for `wait` s: a building under construction is not counted as owned."""
    m=c.faction(f);t=f'nx_EvWait{what}'
    m.add(m.make(f'NX Ev - Init {what}',ALWAYS,[('SET_MILLISECOND_TIMER',t,1.0)],oneshot=True,hard_only=True),
          m.make(f'NX Ev - Build {what}',[here(f)+[money(price),('CAN_BUILD_AT_BASE',ME,'AI_CURRENT_CONSTRUCTION_SITE'),('TIMER_EXPIRED',t),*w] for w in when],
                 [('BUILD_BASE_BUILDING',what,'AI_CURRENT_CONSTRUCTION_SITE','NX_EV_BUILT'),('SET_MILLISECOND_TIMER',t,wait),('INCREMENT_COUNTER',1,f'nx_EvPut{what}')],every=every,hard_only=True))
def no_research_while_saving(c,f):
    U=c.lib('ai_upgrade_execution');n=0
    for s in U.scripts():
        if s.label().startswith(f'NX - Research {f} '):
            for g in groups(s):g.kids.append(U._leaf('Condition',('COUNTER','nx_Save',EQ,0)));n+=1
    if not n:raise ValueError(f'no {f} research scripts')
def apply(c,look=150.0,hold=150.0,behind=2,army=10,cavalry=6):
    for f in('Isengard','Mordor'):
        m=c.faction(f);seen={'nx_EvArch':'g_Opposition_Archers','nx_EvCav':'g_Opposition_Cavalry','nx_EvInf':'g_Opposition_Infantry','nx_EvTech':'AI_Tech_Level'}
        m.add(m.make('NX Ev - Start',ALWAYS,[('SET_COUNTER','nx_EvPlan',1),('SET_MILLISECOND_TIMER','nx_EvHold',float(look))],oneshot=True,hard_only=True),
              m.make('NX Ev - Look',[here(f)],[('SET_COUNTER_TO_COUNTER',a,b) for a,b in seen.items()]
                     +[('SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER','Economy_Flags',ME,'nx_EvMine'),('SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER','Economy_Flags',EN,'nx_EvTheirs'),('COUNTER_MATH_COUNTER','nx_EvTheirs',DIV,'nx_Enemies'),
                       ('SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER','Infantry_All',ME,'nx_EvHorde'),      # my battalions on foot and their pits
                       ('SET_COUNTER_TO_COUNTER','nx_EvLead','nx_EvTheirs'),('COUNTER_MATH_COUNTER','nx_EvLead',SUB,'nx_EvMine')],every=5,hard_only=True))
        def change(to,*when):          # a plan is kept for at least `hold` s
            m.add(m.make(f'NX Ev - Plan {to}',[here(f)+[plan(3-to),('TIMER_EXPIRED','nx_EvHold'),*w] for w in when],
                         [('SET_COUNTER','nx_EvPlan',to),('SET_MILLISECOND_TIMER','nx_EvHold',float(hold)),('INCREMENT_COUNTER',1,'nx_EvChanges')],every=5,hard_only=True))
        few=('COUNTER','nx_EvCav',LT,cavalry);many=('COUNTER','nx_EvCav',GE,cavalry)
        if f=='Isengard':                # wargs when the enemy holds more of the map, unless its cavalry would ride them down or there is no army left to hold the base
            change(2,[('COUNTER','nx_EvLead',GE,behind),few,('COUNTER','nx_EvHorde',GE,army)]);change(1,[('COUNTER','nx_EvLead',LE,-1)],[many])
            m.add(m.make('NX Ev - Raid Too Dear',[here(f)+[plan(2),('COUNTER','nx_EvHorde',LT,army-3)]],[('SET_COUNTER','nx_EvPlan',1),('SET_MILLISECOND_TIMER','nx_EvHold',float(hold)),('INCREMENT_COUNTER',1,'nx_EvChanges')],every=5,hard_only=True))
        else:
            change(2,[many]);change(1,[few])

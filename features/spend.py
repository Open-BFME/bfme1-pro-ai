from core import *
DOC='teams are built at the tech-1 money threshold at every tech level (stock needs 1,250-2,600 banked at tech 2/3, which upgrade buying never leaves)'
ORDER=145
OLD=('g_Economy_Current_Money',GE,'g_ECON_MONEY_REQD_TO_BUILD_TEAM')
def apply(c,add=0):
    # The LVL2/LVL3 counters also drive the tech-level transfer and the Hard money gifts, so they stay; only the
    # team production conditions read a different counter.
    n=0
    for name,m in c.M.items():
        for s in m.scripts():
            for g in groups(s):
                for i,k in enumerate(g.kids):
                    if k.name=='Condition' and read(m,k)==('COUNTER_COUNTER',list(OLD)):
                        g.kids[i]=m._leaf('Condition',('COUNTER_COUNTER',OLD[0],GE,'nx_TeamMoney'));n+=1
    if n<100:raise ValueError(f'only {n} team money conditions found')
    D=c.lib('ai_desires')        # Easy and Medium keep the stock threshold: their scripts share the rewritten conditions
    D.add(D.make('NX - Team Money Hard',ALWAYS,[('SET_FLAG','nx_Hard',1)],oneshot=True,hard_only=True),
          D.make('NX - Team Money',[[('FLAG','nx_Hard',1)]],[('SET_COUNTER_TO_COUNTER','nx_TeamMoney','g_ECON_MONEY_REQD_TO_BUILD_TEAM_TECH_LVL1'),('COUNTER_MATH_VALUE','nx_TeamMoney',ADD,add),
                  ('COUNTER_MATH_COUNTER','nx_TeamMoney',ADD,'nx_Save')],   # nx_Save: what unit_mix is saving for, 0 without it
                 els=[('SET_COUNTER_TO_COUNTER','nx_TeamMoney','g_ECON_MONEY_REQD_TO_BUILD_TEAM')],every=2))
    if c.has('upgrades'):                  # upgrade buying (500) must not outbid a team the AI is saving for; no change while nx_Save is 0
        U=c.lib('ai_upgrade_execution')
        for f in FAC:
            g=groups(need(U,f'NX - Buy {f}'))
            if len(g)!=1:raise ValueError(f'NX - Buy {f} changed')
            g[0].kids.append(U._leaf('Condition',('COUNTER_COUNTER',OLD[0],GE,'nx_TeamMoney')))
    c.say('team money conditions moved to the tech-1 threshold:',n)

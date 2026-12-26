from core import *
from build import feature
DOC='Mordor trains the bodyguards before the catapults: a Haradrim Palace from minute 7, in place of the third Orc Pit if the base is full, three Haradrim battalions (they bring the palace to level 2) and then two of Easterlings, who wait at home for the catapults; no catapult against a castle before the first pikes stand'
ORDER=154                                 # after siege_buy, whose conditions are changed here
NEEDS=('siege_buy','swap_buildings')
PALACE,PIKES,SPEARS='MordorHaradrimPalace','MordorEasterlingHorde','MordorHaradrimHorde'
JOIN='b_AIAttack - Join Attack Weakpoint - Infantry'
def apply(c,start=420.0,pikes=2,spears=2):
    P=feature('evil_plans');S=feature('swap_buildings');also=feature('warg_pack').also;own,money=P.own,P.money
    M=c.faction('Mordor');F='Mordor';A=c.lib('ai_attack_execution');t=f'nx_EvWait{PALACE}'
    open_camp=('COUNTER','nx_Walls',EQ,0);dues=[[w,('TIMER_EXPIRED','nx_GuardTime'),own(GE,1,'MordorTrollCage')] for w in(('COUNTER','nx_Walls',EQ,1),own(GE,1,'MordorSiegeWorks'))]
    M.add(M.make('NX Guards Start',ALWAYS,[('SET_MILLISECOND_TIMER','nx_GuardTime',float(start))],oneshot=True,hard_only=True))
    also(M,f'NX Ev - Build {PALACE}',*[P.here(F)+[money(300),('CAN_BUILD_AT_BASE',ME,S.SITE),('TIMER_EXPIRED',t),*due,own(EQ,0,PALACE)] for due in dues])
    S.rotate(c,F,'PitToPalace','MordorOrcPit',PALACE,300,[[*due,own(EQ,0,PALACE),('TIMER_EXPIRED',t)] for due in dues],keep=2,also=[('SET_MILLISECOND_TIMER',t,120.0)])
    for g in groups(need(M,'NX Ev - Build MordorOrcPit')):g.kids.append(M._leaf('Condition',('COUNTER','nx_Swap',EQ,0)))      # or the third pit is back on its plot before the palace
    also(A,'NX Siege BC - Guards',*[ON+[('FLAG','AI_Attack_On',1),*due,money(350),own(LT,pikes,PIKES)] for due in dues])
    P.rehook(c,F,'Attack - Soldier Team 4',[JOIN])
    # Easterlings need a palace of level 2, and only training raises it: three battalions of Haradrim do
    P.clone(c,F,'Attack - Haradrim Team 2','NX Siege Spears',SPEARS,P.bc(c,'NX Siege BC - Spears',*[[*due,money(240),*n] for due in dues for n in([own(LT,spears,SPEARS)],[own(EQ,0,PIKES),own(LT,spears+2,SPEARS)])]),98,
            [h for h in e.hooks(next(d for d in M.teams() if d['teamName'][1]=='Attack - Haradrim Team 2')) if h!=JOIN])
    P.tune(c,F,'NX Siege Spears',most=spears+2)
    # Against open camps catapults come as before
    def guarded(kids):return [('COUNTER','nx_Walls',EQ,1)] if ('COUNTER',['nx_Walls',EQ,1]) in kids else None
    s=need(A,'NX Late BC - Catapults');new=[]
    for g in groups(s):
        if guarded([read(A,k) for k in g.kids]):g.kids.append(A._leaf('Condition',own(GE,1,PIKES)));continue
        new.append(e.C(g.name,g.ver,g.head,g.kids+[A._leaf('Condition',own(GE,1,PIKES))]));g.kids.append(A._leaf('Condition',open_camp))
    s.kids[len(groups(s)):len(groups(s))]=new
    for team,was,libs in(('Attack - Artillery Team 4','a_BC - Wave 4 Artillery',1),('Attack - Artillery Team Strong','a_BC - Artillery Special',2)):
        g=[(n,*p) for n,p in(read(A,k) for k in groups(need(A,was))[0].kids) if n!='FLAG']
        P.tune(c,F,team,P.bc(c,f'NX Guards BC - {team}',[open_camp,*g],[own(GE,1,PIKES),*g]),libs=libs)

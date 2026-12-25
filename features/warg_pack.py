from core import *
from build import feature
DOC='Isengard against Gondor or Rohan: a Warg Pit from minute 4:30, two or three warg battalions that hunt as one pack from about minute 7, whatever the map looks like; pikes stay with the army'
ORDER=150                                 # after raids, which gives the warg teams their routes
NEEDS=('isengard','raids')
def also(m,name,*whens):
    """More OR groups for an existing script."""
    s=need(m,name);s.kids[len(groups(s)):len(groups(s))]=m.make('x',list(whens),[('NO_OP',)]).kids[:-1]
def apply(c,start=270.0,army=8,pack=2,keep=3):
    P=feature('evil_plans');S=feature('swap_buildings');own,money=P.own,P.money;I=c.faction('Isengard');F='Isengard';W,PIT='IsengardWargRiderHorde','IsengardWargPit'
    riders=('COUNTER','nx_Riders',EQ,1);go=[riders,('TIMER_EXPIRED','nx_PackTime'),('COUNTER','nx_EvHorde',GE,army)];nopit=own(EQ,0,PIT);t=f'nx_EvWait{PIT}'
    I.add(I.make('NX Pack Start',ALWAYS,[('SET_COUNTER','nx_Riders',0),('SET_MILLISECOND_TIMER','nx_PackTime',float(start))],oneshot=True,hard_only=True),
          I.make('NX Pack Enemy',[P.here(F)+[('PLAYER_HAS_OBJECT_COMPARISON',EN,GE,1,x)] for x in('GondorBarracks','GondorStable','GondorArcherRange','RohanStable','RohanArcherRange')],[('SET_COUNTER','nx_Riders',1)],oneshot=True,every=5,hard_only=True))
    also(I,f'NX Ev - Build {PIT}',P.here(F)+[money(800),('CAN_BUILD_AT_BASE',ME,S.SITE),('TIMER_EXPIRED',t),*go,nopit])
    S.rotate(c,F,'FurnaceToWargPit Pack','Furnace',PIT,800,[[*go,nopit,('TIMER_EXPIRED',t)]],keep=keep,also=[('SET_MILLISECOND_TIMER',t,120.0)])
    groups(need(I,'NX Swap WargPitToUrukPit - Sell'))[0].kids.append(I._leaf('Condition',('COUNTER','nx_Riders',EQ,0)))
    also(I,'NX Ev - Save Pit',[*go,nopit]);also(I,'NX Ev - Save Wargs',[*go,own(GE,1,PIT),own(LT,pack,W)])
    ride=lambda k,*w:P.bc(c,f'NX Pack BC {k}',[P.plan(2),money(700)],[*go,*w])
    P.tune(c,F,'NX Raid Team 1',ride(1,money(800)),92,teamUnitMinCount1=(1,pack),teamUnitMaxCount1=(1,pack))
    P.tune(c,F,'NX Raid Team 2',ride(2,money(1800),own(GE,pack,W)))

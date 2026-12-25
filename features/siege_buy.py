from core import *
from build import feature
DOC='siege engines against Gondor and Rohan, who sit in walled castles: Mordor holding its half of the map saves for a Siege Works and two catapults before the Witch-king, with Easterling pikes as their guards; Isengard buys its first ballistae with less in the bank'
ORDER=152                                 # after spend_late, whose buildings and teams these conditions widen
NEEDS=('spend_late','warg_pack')
CASTLES=('GondorCastleBaseKeep','RohanCastleBaseKeep')
def apply(c,start=540.0,bank=2500,pair=2,most=4,pikes=2):
    P=feature('evil_plans');also=feature('warg_pack').also;own,money=P.own,P.money;A=c.lib('ai_attack_execution')
    walls=('COUNTER','nx_Walls',EQ,1);due=('TIMER_EXPIRED','nx_SiegeTime')
    for F,works,old,engine in(('Isengard','IsengardSiegeWorks','Furnace','IsengardBallista'),('Mordor','MordorSiegeWorks','SlaughterHouse','MordorCatapult')):
        m=c.faction(F)
        m.add(m.make(f'NX Siege Start {F}',ALWAYS,[('SET_COUNTER','nx_Walls',0),('SET_COUNTER','nx_SavesSiege',0),('SET_MILLISECOND_TIMER','nx_SiegeTime',start)],oneshot=True,hard_only=True),
              m.make(f'NX Siege Walls {F}',[P.here(F)+[('PLAYER_HAS_OBJECT_COMPARISON',EN,GE,1,k)] for k in CASTLES],[('SET_COUNTER','nx_Walls',1)],els=[('SET_COUNTER','nx_Walls',0)],every=10,hard_only=True))
        t=f'nx_EvWait{works}';price=1500 if F=='Mordor' else bank
        when=[walls,due,own(EQ,0,works),*([('COUNTER','nx_SavesSiege',EQ,1)] if F=='Mordor' else [own(GE,1,'IsengardLurtz')])]
        also(m,f'NX Ev - Build {works}',P.here(F)+[money(price),('CAN_BUILD_AT_BASE',ME,'AI_CURRENT_CONSTRUCTION_SITE'),('TIMER_EXPIRED',t),*when])
        swap=need(m,f'NX Swap {old}To{works} - Sell');g=m.make('x',[[*when,money(price),('TIMER_EXPIRED',t)]],[('NO_OP',)]).kids[0]      # the same rule with a smaller bank
        g.kids+=[k for k in groups(swap)[0].kids if not(read(m,k)[0]=='COUNTER' and read(m,k)[1][0] in('g_Economy_Current_Money','nx_EvKing'))];swap.kids.insert(len(groups(swap)),g)
        also(A,f'NX Late BC - {"Ballistae" if F=="Isengard" else "Catapults"}',ON+[('FLAG','AI_Attack_On',1),walls,money(1000 if F=='Isengard' else 900),own(LT,pair if F=='Mordor' else most,engine)])
    # Isengard sits at the command point limit with money to burn: battalions and Berserkers refill every freed point before the 15 of a ballista are together, so they wait
    I=c.faction('Isengard');s=need(I,'NX Ev - Saving');s.kids+=leafs(I,'ScriptAction',[('SET_COUNTER','nx_SiegeRoom',0),('CALL_SUBROUTINE','NX Siege Room')])
    I.add(I.make('NX Siege Room',[[walls,due,own(GE,1,'IsengardSiegeWorks'),own(LT,most,'IsengardBallista'),('COUNTER','g_Attack_Command_Point_Available',LT,20)]],[('SET_COUNTER','nx_SiegeRoom',1),('SET_COUNTER','nx_Save',1000000)],sub=True))
    for g in groups(need(A,'NX Late BC - Berserkers')):g.kids.append(A._leaf('Condition',('COUNTER','nx_SiegeRoom',EQ,0)))
    # Mordor: holding at least as many plots as the enemy, the works and the first pair come before the Witch-king
    M=c.faction('Mordor');s=need(M,'NX Ev - Saving');s.kids+=leafs(M,'ScriptAction',[('SET_COUNTER','nx_SavesSiege',0),('CALL_SUBROUTINE','NX Ev - Save Siege')])
    M.add(M.make('NX Ev - Save Siege',[[walls,due,('COUNTER','nx_EvLead',LE,0),own(GE,1,'MordorTrollCage'),own(LT,pair,'MordorCatapult')]],
                 [('SET_COUNTER','nx_SavesSiege',1),('SET_COUNTER','nx_EvKing',0),('SET_COUNTER','nx_Save',1100)],sub=True))
    also(M,'NX Ev - Build MordorHaradrimPalace',
        P.here('Mordor')+[money(300),('CAN_BUILD_AT_BASE',ME,'AI_CURRENT_CONSTRUCTION_SITE'),('TIMER_EXPIRED','nx_EvWaitMordorHaradrimPalace'),walls,own(GE,1,'MordorCatapult'),own(EQ,0,'MordorHaradrimPalace')])
    P.tune(c,'Mordor','Attack - Soldier Team 4',P.bc(c,'NX Siege BC - Guards',[own(GE,1,'MordorCatapult'),money(350),own(LT,pikes,'MordorEasterlingHorde')]),98,pikes)

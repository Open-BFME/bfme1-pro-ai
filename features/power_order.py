import re
from core import *
DOC='one Hard science list per faction: the cheap powers top players open with, then the shortest way to the top summon'
ORDER=12
# Stock Hard draws one of three lists. Mordor 02 buys SCIENCE_Devastation and then waits for Call the Horde, which needs
# Scavenger or SCIENCE_Devastation_Mordor, so it never buys again; Mordor 01 buys the Eye seventh, after the 20-point Balrog.
LIST={'Gondor':['Heal','ElvenWood','RangersAllies','EagleAllies','ArmyoftheDead','GandalftheWhite','RohanAllies','CloudBreak_MP'],
      'Rohan':['Draft','Heal','ElvenAllies','EntAllies','ArmyoftheDead','Anduril','ElvenWood_Rohan','CloudBreak_MP'],
      'Isengard':['WarChant','Industry','FreezingRain','BalrogAlly','Taint_Isengard','FueltheFires','PalantirVision','Devastation'],
      'Mordor':['EyeofSauron','Taint','Industry','Darkness','BalrogAlly','Scavenger','CalltheHorde','Devastation']}
def apply(c,**lists):
    S=c.lib('ai_spell_execution')
    stock={s.label() for s in S.scripts() if re.match(r'(Gondor|Rohan|Isengard|Mordor) Spell List 0\d - Hard - ',s.label())}
    if len(stock)!=96:raise ValueError(f'expected 96 stock Hard purchase scripts, found {len(stock)}')
    n=edit_actions(S,lambda name,p:() if name in('PLAYER_PURCHASE_SCIENCE','ENABLE_SCRIPT') else None,only=stock)
    if n!=96+84:raise ValueError(f'stock purchase chains changed: {n} actions removed')
    for f in FAC:
        L=lists[f].split('+') if f in lists else LIST[f]
        if sorted(L)!=sorted(LIST[f]):raise ValueError(f'{f}: list must be a reordering of {LIST[f]}')
        name=lambda i:f'NX - Buy {f} {i+1} {L[i]}'
        for i,sci in enumerate(L):
            S.add(S.make(name(i),[[('SKIRMISH_PLAYER_FACTION',ME,f),('FLAG','AI_Spells_On',1),('PLAYER_CAN_PURCHASE_SCIENCE',ME,'SCIENCE_'+sci)]],
                         [('PLAYER_PURCHASE_SCIENCE',ME,'SCIENCE_'+sci),('COUNTER_MATH_VALUE','nx_powBought',ADD,1)]+([('ENABLE_SCRIPT',name(i+1))] if i+1<len(L) else []),
                         oneshot=True,active=i==0,every=5,hard_only=True))

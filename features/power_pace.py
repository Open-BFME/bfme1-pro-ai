from core import *
DOC='a power is not bought before the minute at which a fast top player buys it, however many points the AI has from kills'
ORDER=13
NEEDS=('power_order',)
# Minutes. Neither earlier than a quarter of the top-40 players who buy that power have it, nor (within half a minute)
# earlier than the fastest tenth own that many powers (268 ranked replays).
MINUTE={'Gondor':{'ElvenWood':5,'RangersAllies':9,'GandalftheWhite':12.5,'RohanAllies':16.5,'EagleAllies':20,'CloudBreak_MP':24.5,'ArmyoftheDead':27},
        'Rohan':{'Heal':5,'ElvenAllies':8,'Anduril':12,'ElvenWood_Rohan':16,'CloudBreak_MP':20.5,'EntAllies':21,'ArmyoftheDead':31.5},
        'Isengard':{'Industry':5,'PalantirVision':7,'Taint_Isengard':11,'Devastation':16,'FreezingRain':17,'FueltheFires':19.5,'BalrogAlly':29},
        'Mordor':{'Taint':3.5,'Industry':6,'Scavenger':9,'Devastation':12,'CalltheHorde':14.5,'Darkness':16.5,'BalrogAlly':21}}
TICK=15
def apply(c,scale=1.0):
    S=c.lib('ai_spell_execution');left={(f,s):m for f in FAC for s,m in MINUTE[f].items()}
    S.add(S.make('NX - Power clock',ALWAYS,[('COUNTER_MATH_VALUE','nx_clock',ADD,1)],every=TICK))
    for sc in S.scripts():
        l=sc.label()
        if not l.startswith('NX - Buy '):continue
        f,_,sci=l[9:].split();m=left.pop((f,sci),None)
        if m is None:continue                       # the opening power has no minute
        for g in groups(sc):g.kids.append(S._leaf('Condition',('COUNTER','nx_clock',GE,round(m*scale*60/TICK))))
    if left:raise ValueError(f'no purchase script for {sorted(left)}')

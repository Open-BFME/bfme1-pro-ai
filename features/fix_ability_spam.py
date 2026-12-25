import re
from core import *
DOC='a hero ability is ordered once and then left alone for `hold` seconds (stock repeats the order every 1 to 3 s for as long as the button reads ready)'
ORDER=144
ORDERS=('TEAM_USE_COMMANDBUTTON_ABILITY','TEAM_ALL_USE_COMMANDBUTTON_ON_NEAREST_ENEMY_UNIT','TEAM_ALL_USE_COMMANDBUTTON_ON_NEAREST_KINDOF',
        'TEAM_ALL_USE_COMMANDBUTTON_ON_NEAREST_OBJECTTYPE','TEAM_ALL_USE_COMMANDBUTTON_ON_NEAREST_ENEMY_BUILDING','CALL_SUBROUTINE')
def apply(c,hold=6):
    # Flags and timers are per player and a player has one of each hero, so one flag per rule is enough. The flag is cleared
    # by a player script, because a hook only runs while its team exists.
    H=c.lib('lib_hero_behaviors');S=c.lib('ai_spell_execution');n=0
    for sc in list(H.scripts()):
        l=sc.label()
        if not(l.startswith('NX pow2 - ') or re.match(r'b_\w+ - Use ',l)):continue
        if 'Switch' in l:continue           # weapon toggles keep EA's timing
        conds=[nm for g in groups(sc) for nm,_ in(read(H,k) for k in g.kids)]
        if not any(x.startswith('SKIRMISH_COMMAND_BUTTON_READY') for x in conds) or len(groups(sc))!=1:continue
        if not any(a[0] in ORDERS for a in H.actions(sc)):continue      # auto-ability switches are not orders
        flag=f'NX calm {l}';n+=1
        groups(sc)[0].kids.append(H._leaf('Condition',('FLAG',flag,0)))
        sc.kids+=[H._leaf('ScriptAction',a) for a in(('SET_FLAG',flag,1),('SET_MILLISECOND_TIMER',flag,float(hold)),('COUNTER_MATH_VALUE','nx_calm',ADD,1))]
        S.add(S.make(flag,[[('FLAG',flag,1),('TIMER_EXPIRED',flag)]],[('SET_FLAG',flag,0)],every=1))
    if n<30:raise ValueError(f'only {n} hero ability rules found')
    c.say('hero ability rules calmed:',n)

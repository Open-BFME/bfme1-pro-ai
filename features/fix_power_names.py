from core import *
DOC='Rohan casts Elven Wood and Isengard casts Taint (their stock team rules name the Gondor and Mordor powers, which they cannot buy)'
ORDER=42
# faction, stock team rule, the power it names, the power this faction's science unlocks, how often the stock rule runs
FIX=(('Rohan','b_Spell - Elven Wood - When Ready & Attacking','SpellBookElvenWood','SpellBookElvenWoodRohan',0),
     ('Isengard','b_Spell - Taint - When Attacking','SpellBookTaint','SpellBookTaintIsengard',2))
def apply(c):
    S=c.lib('ai_spell_execution')
    for f,hook,old,new,every in FIX:
        sc=need(S,hook);swap=lambda t:tuple(new if x==old else x for x in t);name=f'NX pow2 - {new}'
        when=[[swap((nm,*ps)) for nm,ps in(read(S,k) for k in g.kids)] for g in groups(sc)];do=[swap(a) for a in S.actions(sc)]
        if sum(new in a for a in do)!=1 or sum(new in x for g in when for x in g)<1:raise ValueError(f'{hook}: does not test and cast {old}')
        S.add(S.make(name,when,do+[('COUNTER_MATH_VALUE','nx_pow2'+new[9:],ADD,1)],sub=True,every=every))
        m=c.faction(f);ts=m.teams();n=0
        for d in ts:
            for k,v in d.items():
                if k.startswith('teamGenericScriptHook') and v[1]==hook:d[k]=(v[0],name);n+=1
        if not n:raise ValueError(f'{f}: no team carries {hook}')
        m.set_teams(ts);c.say(f'{f}: {n} teams now cast {new}')

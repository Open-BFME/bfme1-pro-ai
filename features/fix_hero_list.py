from core import *
DOC="EA's Hero_Units list gets the heroes it lacks (Gandalf, Sharku, Gothmog; gollum=1 adds Gollum), so `heroes`, `stuns` and the stock rules that count enemy heroes see them"
ORDER=9
MISSING=('GondorGandalf','IsengardSharku','MordorGothmogMultiplayer')
def apply(c,gollum=0):
    # Gollum is off by default: with `heroes` every team would give a lone scout the target priority of Gandalf
    O=c.lib('lib_object_lists');init=need(O,'g_Init - Hero Lists');add=MISSING+('NeutralGollum',)*bool(gollum)
    objects='\n'.join(p.read_text('latin1') for p in INI.glob('object/**/*.ini'))
    known={a[2] for a in O.actions(init) if a[:2]==('OBJECTLIST_ADDOBJECTTYPE','Hero_Units')}
    if len(known)<20 or known&set(add):raise ValueError(f'stock hero list changed: {sorted(known)}')
    for t in add:
        if not re.search(rf'^Object {t}\s*$',objects,re.M):raise ValueError(f'no object {t} in the ini files')
        init.kids.append(O._leaf('ScriptAction',('OBJECTLIST_ADDOBJECTTYPE','Hero_Units',t)))

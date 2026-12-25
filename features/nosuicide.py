from core import *
DOC='do not sell the base while an ally still has production buildings'
ORDER=90
def apply(c):
    D=c.lib('ai_desires');g=groups(need(D,'g_Global - AI Suicide'))
    if len(g)!=1:raise ValueError('AI Suicide: expected one condition group')
    g[0].kids.append(D._leaf('Condition',('PLAYER_HAS_OBJECT_COMPARISON',AL,EQ,0,'Factory_Buildings')))

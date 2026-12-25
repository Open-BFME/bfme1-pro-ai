from core import *
DOC='tech level 1 to 2 no longer stalls when an economy building reaches level 3 during the ramp (stock deadlock: Gondor stayed at tech 1 for whole games and never got the tech-3 money)'
ORDER=144
def apply(c):
    # "Transfer to Level 2 From 1" raises the team threshold by 50 every 10 s but only while gf_TechTree_Econ_Lvl3 is 0, and
    # "Transfer to Level 3 From 2" only runs at tech 2. A farm that reaches level 3 during the 190 s ramp ends both for good.
    D=c.lib('ai_desires');g=groups(need(D,'g_TechTree - Transfer to Level 2 From 1'))
    if len(g)!=1:raise ValueError('tech transfer script changed')
    keep=[k for k in g[0].kids if read(D,k)!=('FLAG',['gf_TechTree_Econ_Lvl3',0])]
    if len(keep)!=len(g[0].kids)-1:raise ValueError([read(D,k) for k in g[0].kids])
    g[0].kids=keep

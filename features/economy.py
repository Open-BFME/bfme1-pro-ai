from core import *
DOC='more base economy buildings allowed at tech 1 and 2 (top players: 7 by 10 minutes, Rohan 5; stock 3 then 4)'
ORDER=130
def apply(c,tech1=5,tech2=7,rohan1=4,rohan2=5):
    for f,m in c.SK.items():
        a,b=(rohan1,rohan2) if f=='Rohan' else (tech1,tech2)
        cap={'g_PREDBUILD_MAX_ECON':a,'g_PREDBUILD_MAX_ECON_TECHLVL1':a,'g_PREDBUILD_MAX_ECON_TECHLVL2':b};hit=[]
        def raise_cap(n,p):
            if n=='SET_COUNTER' and p[0] in cap:hit.append(p[0]);return (n,p[0],cap[p[0]])
        edit_actions(m,raise_cap,only={'g_Init - Initialize Predictive Building Values'})
        if sorted(hit)!=sorted(cap):raise ValueError((f,hit))

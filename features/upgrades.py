import re
from core import *
DOC='research when affordable (in the order top players use), every team buys what is researched'
ORDER=20
TECH={'Gondor':[('ForgedBlades','GondorForge'),('HeavyArmor','GondorForge'),('KnightShield','GondorStable'),('BasicTraining','GondorForge'),('FireArrows','GondorArcherRange'),('FireStones','GondorWorkshop')],
      'Rohan':[('HorseShield','RohanStable'),('ForgedBlades','RohanArmory'),('HeavyArmor','RohanArmory'),('BasicTraining','RohanArmory'),('FireArrows','RohanArcherRange')],
      'Isengard':[('BasicTraining','IsengardArmory'),('HeavyArmor','IsengardArmory'),('ForgedBlades','IsengardArmory'),('FireArrows','IsengardArmory')],
      'Mordor':[('BasicTraining','MordorOrcPit'),('FireArrows','MordorOrcPit')]}
def apply(c,research_money=1000,step=100,buy_money=500):
    U=c.lib('ai_upgrade_execution')
    for f,L in TECH.items():
        for i,(u,bld) in enumerate(L):     # each step needs a little more spare money, which gives the order
            U.add(U.make(f'NX - Research {f} {u}',[ON+[('SKIRMISH_PLAYER_FACTION',ME,f),('FLAG','AI_Upgrades_On',1),
                ('COUNTER','g_Economy_Current_Money',GE,research_money+step*i),('PLAYER_HAS_OBJECT_COMPARISON',ME,GE,1,bld)]],
                [('AI_PLAYER_BUILD_UPGRADE',ME,f'Upgrade_Technology{f}{u}')],every=20,hard_only=True))
        U.add(U.make(f'NX - Buy {f}',[ON+[('COUNTER','g_Economy_Current_Money',GE,buy_money),('TEAM_THREAT_LEVEL',T,LT,20.0,200.0)]],
            [('TEAM_USE_COMMANDBUTTON_ABILITY',T,f'Command_PurchaseUpgrade{f}{u}') for u,_ in L],sub=True,every=8))
    kinds=('Heavy Armor','Swords - Forged Blades','Fire Arrows','Horse Shields','Fire Stones')
    drop={f'b_Upgrades - {a} - {b}' for a in('Need','Death') for b in kinds}|{f'b_Upgrades - Need {b}' for b in kinds}
    for f in FAC:
        m=c.faction(f);ts=m.teams();n=0
        for d in ts:
            h=e.hooks(d)
            if any(x in drop or re.match(rf'G {f} .* Upgrade',x) for x in h):
                e.set_hooks(d,[x for x in h if x not in drop and not re.match(rf'G {f} .* Upgrade',x)]+[f'NX - Buy {f}']);n+=1
        m.set_teams(ts);c.say(f,'teams given upgrade buying:',n)

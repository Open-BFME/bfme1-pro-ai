from core import *
DOC='Cripple, Wounding Arrow and Smite go on an enemy hero when one is in sight (stock: nearest enemy of any kind)'
ORDER=120
def apply(c):
    H=c.lib('lib_hero_behaviors')
    for script,cmd,ref in(('b_Lurtz - Use Cripple on Enemy Sighted','Command_LurtzCripple','AI_HERO_LURTZ'),
                          ('b_Faramir - Use Wound Arrow on Enemy Sighted','Command_SpecialAbilityWoundArrow','AI_HERO_FARAMIR'),
                          ('b_Eowyn - Use Smite on Enemy Sighted','Command_EowynSmite','AI_HERO_EOWYN')):
        old=('TEAM_ALL_USE_COMMANDBUTTON_ON_NEAREST_ENEMY_UNIT',T,cmd)
        if H.actions(need(H,script))!=[old]:raise ValueError(script)
        edit_actions(H,lambda n,p:('CALL_SUBROUTINE',f'NX - Aim {cmd}'),only={script})
        H.add(H.make(f'NX - Aim {cmd}',[[('TYPE_SIGHTED',ref,'Hero_Units',EN)]],[('TEAM_ALL_USE_COMMANDBUTTON_ON_NEAREST_KINDOF',T,cmd,'HERO')],els=[old],sub=True))

from core import *
DOC="Saruman's Wizard Blast and Dominate are ordered onto the nearest enemy unit (stock orders them with no target, though their buttons need one)"
ORDER=121
RULES=(('b_Saruman - Use Wizard Blast on High Threat','Command_SpecialAbilityIsengardWizardBlast'),
       ('b_Saruman - Use Dominate on High Threat','Command_SpecialAbilityDominateEnemy'))
def apply(c):
    H=c.lib('lib_hero_behaviors')
    for rule,cmd in RULES:
        # Gandalf's Wizard Blast rule already uses this action; for a button that needs a position it fires at the unit's position
        if H.actions(need(H,rule))!=[('TEAM_USE_COMMANDBUTTON_ABILITY',T,cmd)]:raise ValueError(f'{rule}: {H.actions(need(H,rule))}')
        if edit_actions(H,lambda n,p:('TEAM_ALL_USE_COMMANDBUTTON_ON_NEAREST_ENEMY_UNIT',T,cmd),only={rule})!=1:raise ValueError(rule)

from core import *
DOC='enemy heroes rated `priority` against 50 for troops (target choice is priority - distance/80)'
ORDER=30
def apply(c,priority=51):
    def up(n,p):
        if n=='SET_ATTACK_PRIORITY_THING' and p[1]=='Hero_Units':return (n,p[0],p[1],priority)
    if not edit_actions(c.lib('lib_priority_lists'),up):raise ValueError('no hero priorities found')

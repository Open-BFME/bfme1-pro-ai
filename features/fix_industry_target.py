from core import *
DOC="Isengard's Industry goes on a Furnace while it has no slaughterhouse (stock aims at a SlaughterHouse only and fires into nothing)"
ORDER=43
def apply(c):
    S=c.lib('ai_spell_execution');rule='b_Spell - Industry - When Ready'
    fire=lambda t:('FIRE_SPECIAL_POWER_ON_NEAREST_OBJECTTYPE_BY_PLAYER',ME,'SpellBookIndustry',t,'AI Spellbook',ME)
    has=lambda t,cmp,n:('PLAYER_HAS_OBJECT_COMPARISON',ME,cmp,n,t)
    if S.actions(need(S,rule))!=[fire('SlaughterHouse')] or len(groups(need(S,rule)))!=1:raise ValueError('stock Industry rule changed')
    # Isengard buys Industry second and has no slaughterhouse for about four minutes; a Furnace takes the bonus too (INDUSTRY_AFFECTED)
    groups(need(S,rule))[0].kids.append(S._leaf('Condition',has('SlaughterHouse',GE,1)))
    S.add(S.make('NX pow2 - Industry Furnace',[[('SKIRMISH_SPECIAL_POWER_READY',ME,'SpellBookIndustry'),has('SlaughterHouse',EQ,0),has('Furnace',GE,1)]],
                 [fire('Furnace'),('COUNTER_MATH_VALUE','nx_pow2IndustryFurnace',ADD,1)],sub=True))
    need(S,'g_Spells - Run Evil Spells {Non-Team-Specific}').kids.append(S._leaf('ScriptAction',('CALL_SUBROUTINE','NX pow2 - Industry Furnace')))

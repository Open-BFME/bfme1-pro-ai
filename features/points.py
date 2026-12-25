from core import *
DOC='Hard gets +1 power-point rank every `every` seconds (EA\'s campaign "Point Giver")'
ORDER=10
def apply(c,every=45):
    S=c.lib('ai_spell_execution')
    S.add(S.make('NX - Point Giver',[ON+[('FLAG','AI_Spells_On',1)]],[('PLAYER_ADD_RANKLEVEL',ME,1)],every=every,hard_only=True))

from core import *
DOC='Rohan casts Draft again as soon as a new peasant battalion stands there (EA: only with three uncombined ones); peasants already combined with archers count'
ORDER=173
HOOK='b_Spell - Draft - Have Peasants';UNITS=('RohanPeasantHorde','RohanPeasantArcherComboHorde')
def apply(c):
    S=c.lib('ai_spell_execution');R=c.faction('Rohan');cast=S.actions(need(S,HOOK));ready=('SKIRMISH_SPECIAL_POWER_READY',ME,'SpellBookDraft')
    if edit_actions(S,lambda n,p:() if n=='CALL_SUBROUTINE' and p[0]==HOOK else None)!=1:raise ValueError(HOOK)
    count=[('SET_COUNTER','nx_DraftNow',0)]
    for u in UNITS:count+=[('SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER',u,ME,'nx_DraftN'),('COUNTER_MATH_COUNTER','nx_DraftNow',ADD,'nx_DraftN')]
    # nx_DraftDone: how many of the living battalions have had it. Losses lower it, so a replacement counts as new.
    R.add(R.make('NX Draft Start',ALWAYS,[('SET_COUNTER','nx_DraftDone',0)],oneshot=True),
          R.make('NX Draft',[ON+[('SKIRMISH_PLAYER_FACTION',ME,'Rohan'),('FLAG','AI_Spells_On',1)]],count+[('CALL_SUBROUTINE','NX Draft Losses'),('CALL_SUBROUTINE','NX Draft Cast')],every=2),
          R.make('NX Draft Losses',[[('COUNTER_COUNTER','nx_DraftNow',LT,'nx_DraftDone')]],[('SET_COUNTER_TO_COUNTER','nx_DraftDone','nx_DraftNow')],sub=True),
          R.make('NX Draft Cast',[[ready,('COUNTER_COUNTER','nx_DraftNow',GT,'nx_DraftDone')]],cast+[('SET_COUNTER_TO_COUNTER','nx_DraftDone','nx_DraftNow'),('INCREMENT_COUNTER',1,'nx_Drafts')],sub=True))

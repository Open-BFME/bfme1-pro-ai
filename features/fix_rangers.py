from core import *
DOC='summoned Rangers join their team and get orders (stock enables "Recruit Ranger Allies", a script that does not exist)'
ORDER=41
def apply(c):
    S=c.lib('ai_spell_execution')
    if S.find('Recruit Ranger Allies') is not None or S.actions(need(S,'Recruit Elven Allies 1'))!=[('RECRUIT_TEAM','Ranger Allies',0)]:raise ValueError('stock ranger recruit scripts changed')
    if edit_actions(S,lambda n,p:('ENABLE_SCRIPT','Recruit Elven Allies 1') if n=='ENABLE_SCRIPT' and p[0]=='Recruit Ranger Allies' else None)!=1:raise ValueError('no ranger cast rule')

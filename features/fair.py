from core import *
import re
DOC="takes EA's Hard bonuses away from this AI only: damage, armour and production in percent (EA: 150, 50, 150; honest: 100, 0, 100), gifts = share of the script money that stays"
ORDER=999                                 # after every feature that gives money
GRANTED,LIST='Upgrade_HardAIMultiPlayer','HardAIMultiPlayer_Bonus';OURS,UNDO='Upgrade_ProAIFair','ProAIFair_Undo'
def once(text,pattern,new):
    text,n=re.subn(pattern,lambda m:m[0]+new,text,flags=re.M|re.S)
    if n!=1:raise ValueError(f'{n} places for {pattern}')
    return text
def ea(ini):
    """EA's bonus as {modifier: percent}."""
    body=re.search(rf'^ModifierList {LIST}\b(.*?)^End',ini,re.M|re.S)[1]
    return {k:float(v) for k,v in re.findall(r'^\s*Modifier\s*=\s*(\w+)\s+([\d.]+)%',body,re.M)}
def apply(c,damage=100,armour=0,production=100,gifts=0):
    # The engine gives every unit and building of a Hard AI an upgrade that carries the bonus, whoever that AI is, and the first
    # ones before any script has run. So the bonus stays, and a second list cancels it for a player who owns our upgrade.
    I=c.files.get('data/ini/attributemodifier.ini') or (INI/'attributemodifier.ini').read_text('latin1');have=ea(I)
    if set(have)!={'DAMAGE_MULT','ARMOR','PRODUCTION'}:raise ValueError(have)
    undo=f'''

ModifierList {UNDO}
    Category = LEADERSHIP
    Modifier = DAMAGE_MULT {100*damage/have['DAMAGE_MULT']:.5f}%
    Modifier = ARMOR {armour-have['ARMOR']:.5f}%
    Modifier = PRODUCTION {100*production/have['PRODUCTION']:.5f}%
    Duration = 0
End'''
    c.files['data/ini/attributemodifier.ini']=once(I,rf'^ModifierList {LIST}\b.*?^End',undo)
    c.files['data/ini/upgrade.ini']=(INI/'upgrade.ini').read_text('latin1')+f'\nUpgrade {OURS}\nEnd\n'
    module=f'''

	InheritableModule
		Behavior = AttributeModifierUpgrade ModuleTag_ProAIFair
			TriggeredBy = {GRANTED} {OURS}
			RequiresAllTriggers = Yes
			AttributeModifier = {UNDO}
		End
	End'''
    c.files['data/ini/default/object.ini']=once((INI/'default/object.ini').read_text('latin1'),rf'^\tInheritableModule\s+Behavior = AttributeModifierUpgrade ModuleTag_HardMPBonus.*?^\tEnd',module)
    e._signatures().setdefault(('ScriptAction','GIVE_PLAYER_UPGRADE'),(2,419,[(11,'s'),(33,'s')],b''))      # template 419 in script_engine.cpp
    D=c.lib('ai_desires');D.add(D.make('NX - Fair',ALWAYS,[('GIVE_PLAYER_UPGRADE',ME,OURS)],oneshot=True,hard_only=True))
    n=0
    def less(name,p):
        nonlocal n
        if name=='PLAYER_GIVE_MONEY':n+=1;return (name,p[0],round(p[1]*gifts/100)) if gifts else ()
    for lib in [*c.SK.values(),*map(c.faction,FAC),c.lib('lib_economy_behaviors')]:
        for s in lib.scripts():
            if not s.label().endswith((' - Medium',' - Easy')):edit_actions(lib,less,only={s.label()})
    c.say('money gifts changed:',n)

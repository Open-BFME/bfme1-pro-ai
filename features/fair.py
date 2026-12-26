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
    if not 0<=gifts<=100:raise ValueError(f'gifts must be a percentage from 0 to 100, got {gifts}')
    if gifts==100:return
    # The plot teams and several tech payments are shared. Their names don't tell us which difficulty is running them.
    need(D,'NX - Fair').kids.append(D._leaf('ScriptAction',('SET_FLAG','nx_Fair',1)))
    def less(name,p):
        if name!='PLAYER_GIVE_MONEY':return
        if p[0]!=ME:raise ValueError(f'unexpected money recipient: {p}')
        sub=f'NX Fair - Gift {p[1]}'
        if not D.find(sub):
            amount=round(p[1]*gifts/100)
            D.add(D.make(sub,[[('FLAG','nx_Fair',0)]],[(name,*p)],els=[(name,ME,amount)] if amount else [],sub=True))
        return ('CALL_SUBROUTINE',sub)
    n=sum(edit_actions(lib,less) for lib in [*c.SK.values(),*map(c.faction,FAC),c.lib('lib_economy_behaviors')])
    c.say('Hard money gifts changed:',n)
    walls(c)
def cost(upgrade):
    ini=(INI/'upgrade.ini').read_text('latin1');v=re.search(rf'^Upgrade {upgrade}\b.*?^\s*BuildCost\s*=\s*(\S+)',ini,re.M|re.S)[1]
    return int(v if v.isdigit() else re.search(rf'^#define\s+{v}\s+(\d+)',(INI/'gamedata.ini').read_text('latin1'),re.M)[1])
def walls(c,spare=1000):
    # The script action that puts up castle towers, wall trebuchets and posterns takes no money, so EA's Gondor and Rohan get them for nothing.
    # Hard pays the list price, and only from money it can spare: EA orders Rohan's first tower ten seconds into the match.
    U=c.lib('ai_upgrade_execution');n=0
    U.add(U.make('NX Fair - Walls',ALWAYS,[('SET_FLAG','nx_Fair',1)],oneshot=True,hard_only=True))      # here as well, because EA's first postern comes before `NX - Fair` has run
    for s in [s for s in U.scripts() if any(a[0]=='UPGRADE_NEAREST_WALL' for a in U.actions(s))]:
        price=sum(cost(a[2]) for a in U.actions(s) if a[0]=='UPGRADE_NEAREST_WALL');pay=f'NX Fair - Pay {price}'
        if not U.find(pay):U.add(U.make(pay,[[('FLAG','nx_Fair',1)]],[('PLAYER_GIVE_MONEY',ME,-price)],sub=True))
        old=[[(q[0],*q[1]) for q in(read(U,k) for k in g.kids)] for g in groups(s)]
        rest=[k for k in s.kids if k.name!='OrCondition']
        s.kids=[e.C('OrCondition',1,b'',leafs(U,'Condition',g+who)) for g in old for who in([('FLAG','nx_Fair',0)],[('FLAG','nx_Fair',1),('PLAYER_HAS_CREDITS',price+spare,LE,ME)])]+rest+leafs(U,'ScriptAction',[('CALL_SUBROUTINE',pay)]);n+=1
    if n!=12:raise ValueError(f'{n} wall scripts')
    c.say('wall upgrades that Hard now pays for:',n)

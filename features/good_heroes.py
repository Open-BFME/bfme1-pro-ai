from core import *
from build import feature
DOC='Gondor and Rohan buy their main heroes one after another at human times or earlier (Boromir, Faramir, Gandalf; Theoden, Eomer, Legolas, Aragorn, Gimli, Eowyn), saving for the next one, and buy a fallen hero again; between two heroes one upgrade is researched'
ORDER=150                                 # after unit_mix (141) and spend (145)
NEEDS=('spend','upgrades','sell_finished')
# unit, price, minute it is due, money in the bank before saving starts (a 6,300 hero must not starve the army), hero team
HEROES={'Gondor':[('GondorBoromir',1500,3.5,0,'Hero - Boromir'),('GondorFaramir',1300,6,0,'Hero - Faramir'),('GondorGandalf',6300,9,2500,'Hero - Gandalf')],
        'Rohan':[('RohanTheoden',1300,3.5,0,'Hero - Team Theoden'),('RohanEomer',1400,5.5,0,'Hero - Team Eomer'),('RohanLegolas',2800,8,800,'Hero - Team Legolas'),
                 ('GondorAragornMP',3500,10,1000,'Hero - Team Aragorn'),('RohanGimli',2200,12,1000,'Hero - Team Gimli'),('RohanEowyn',1200,13,500,'Hero - Team Eowyn')]}
def apply(c,early=0,again=20,turn=70,rest=90,research=1000,siege=1600,arrive=90):
    A=c.lib('ai_attack_execution');U=c.lib('ai_upgrade_execution');TECH=feature('upgrades').TECH
    if c.has('unit_mix'):                 # its Rohirrim saving and this one share nx_Save; the higher need wins
        R=c.faction('Rohan')
        def mix(n,p):
            if n=='SET_COUNTER' and p[0]=='nx_Save':return (n,'nx_SaveMix',p[1])
        s=need(R,'NX - Save For RohanRohirrimHorde')
        if edit_actions(R,mix,only={s.label()})!=2:raise ValueError('unit_mix saving changed')
    # Many team conditions (Rohan's peasants for one) do not look at the bank, so nothing could ever be saved for next to them. Read
    # from the teams as they are now, because combos and others give teams conditions of their own.
    # ("a_BC - Elven Allies" is named by a stock team but exists nowhere; that team is only filled by the summon.)
    gate=('COUNTER_COUNTER','g_Economy_Current_Money',GE,'nx_HeroSave');done=[]
    for f in HEROES:
        for d in c.faction(f).teams()+c.SK[f].teams():
            cond=d.get('teamProductionCondition',(3,''))[1]
            if not cond or cond in done or cond=='a_BC - Elven Allies' or d['teamName'][1].startswith(('Economy','Hero')):continue
            lib=next((m for m in(c.SK[f],c.faction(f),A,*c.M.values()) if m.find(cond)),None)
            if lib is None:raise ValueError(f'{f} {d["teamName"][1]}: no script {cond}')
            for g in groups(need(lib,cond)):
                if not any(read(lib,k)[1][-1]=='nx_TeamMoney' for k in g.kids):g.kids.append(lib._leaf('Condition',gate));done.append(cond)
    c.say('team conditions that now wait for the hero:',sorted(set(done)))
    calm=[('COUNTER',f'g_Defense_MainBase_{x}_Threat - Hard',LT,25) for x in('Front','Back','Left','Right','Center')]
    for f,L in HEROES.items():
        m=c.faction(f);here=ON+[('SKIRMISH_PLAYER_FACTION',ME,f)];ts=m.teams();subs=[]
        for i,(u,price,minute,bank,team) in enumerate(L,1):
            t=f'nx_HeroT{i}'
            m.add(m.make(f'NX Hero - {u} Clock',[here],[('SET_MILLISECOND_TIMER',t,max(5.0,60.0*(minute-early)))],oneshot=True))
            missing=('PLAYER_HAS_OBJECT_COMPARISON',ME,EQ,0,u)
            # while he lives his clock is held at `again` seconds, so a fallen hero is due again that long after his death
            m.add(m.make(f'NX Hero - {u} Alive',[here+[('PLAYER_HAS_OBJECT_COMPARISON',ME,GE,1,u)]],[('SET_MILLISECOND_TIMER',t,float(again))],every=5),
                  # his arrival gives the next turn at the bank to research, until one is finished or `turn` seconds are over
                  m.make(f'NX Hero - {u} Arrived',[here+[('PLAYER_HAS_OBJECT_COMPARISON',ME,GE,1,u),('COUNTER',f'nx_HeroHere{i}',EQ,0)]],
                         [('SET_COUNTER',f'nx_HeroHere{i}',1),('INCREMENT_COUNTER',1,'nx_HeroXBought'),('SET_COUNTER','nx_ResearchTurn',1),('SET_COUNTER_TO_COUNTER','nx_TechBefore','nx_Tech_Any'),
                          ('SET_MILLISECOND_TIMER','nx_TurnOver',float(turn))],every=2),
                  m.make(f'NX Hero - {u} Gone',[here+[missing,('COUNTER',f'nx_HeroHere{i}',EQ,1)]],[('SET_COUNTER',f'nx_HeroHere{i}',0)],every=2))
            # called last to first, so the first missing hero that is due wins. The cheap ones (a minute's income) are bought in a siege too.
            subs.append(m.make(f'NX Hero - {u} Due',[[('TIMER_EXPIRED',t),missing,('COUNTER','nx_ResearchTurn',EQ,0),('TIMER_EXPIRED','nx_HeroOnTheWay'),('COUNTER','g_Economy_Current_Money',GE,bank),*(calm if price>siege else ())]],
                               [('SET_COUNTER','nx_Hero',i),('SET_COUNTER','nx_HeroSave',price),('SET_COUNTER','nx_HeroLow',price-600)],sub=True))
            A.add(A.make(f'NX BC - {u}',[ON+[('FLAG','AI_Attack_On',1),('COUNTER','nx_Hero',EQ,i),('COUNTER','g_Economy_Current_Money',GE,price)]],[('NO_OP',)],sub=True))
            d=[d for d in ts if d['teamName'][1]==team]
            if len(d)!=1 or d[0]['teamUnitType1'][1]!=u:raise ValueError(f'{f} {team} changed')
            d[0].update(teamProductionCondition=(3,f'NX BC - {u}'),teamProductionPriority=(1,130-i))
            # He comes alone. An escort the bank cannot pay for would hold him back, and these teams reinforce themselves: Theoden's
            # and Eomer's ordered up to four battalions of riders at 600-1,000 past every saving rule.
            for j in range(2,8):
                if f'teamUnitMinCount{j}' in d[0]:d[0][f'teamUnitMinCount{j}']=d[0][f'teamUnitMaxCount{j}']=(1,0)
        m.set_teams(ts);m.add(*subs)
        # A fallen hero takes over a minute from payment to arrival, and until then he still counts as missing. The bank having held his
        # price and then dropped by 600 or more is the payment; without this the army waited with 1,500 idle until he walked out.
        m.add(m.make(f'NX Hero - {f} No Order',[here],[('SET_COUNTER','nx_HeroRich',0),('SET_MILLISECOND_TIMER','nx_HeroOnTheWay',1.0)],oneshot=True),
              m.make(f'NX Hero - {f} Price Banked',[here+[('COUNTER','nx_Hero',GT,0),('COUNTER_COUNTER','g_Economy_Current_Money',GE,'nx_HeroSave')]],[('SET_COUNTER','nx_HeroRich',1)],every=1),
              m.make(f'NX Hero - {f} Paid',[here+[('COUNTER','nx_HeroRich',EQ,1),('COUNTER','nx_Hero',GT,0),('COUNTER_COUNTER','g_Economy_Current_Money',LE,'nx_HeroLow')]],
                     [('SET_COUNTER','nx_HeroRich',0),('SET_COUNTER','nx_Hero',0),('SET_COUNTER','nx_HeroSave',0),('SET_COUNTER_TO_COUNTER','nx_Save','nx_SaveMix'),('INCREMENT_COUNTER',1,'nx_HeroXPaid'),
                      ('SET_MILLISECOND_TIMER','nx_HeroOnTheWay',float(arrive))],every=1))
        first=[('COUNTER','nx_HeroHere1',EQ,0),('TIMER_EXPIRED','nx_HeroT1')]      # the faction's first hero (Boromir, Theoden) has fallen: he comes before research
        m.add(m.make(f'NX Hero - {f} Next',[here],[('SET_COUNTER','nx_Hero',0),('SET_COUNTER','nx_HeroSave',0),*[('CALL_SUBROUTINE',s.label()) for s in reversed(subs)],
                     ('CALL_SUBROUTINE',f'NX Hero - {f} Save'),('CALL_SUBROUTINE',f'NX Hero - {f} No Save'),('CALL_SUBROUTINE',f'NX Hero - {f} Research Save')],every=5),
              m.make(f'NX Hero - {f} Save',[[('COUNTER','nx_Hero',GT,0)]],[('SET_COUNTER_TO_COUNTER','nx_Save','nx_HeroSave')],sub=True),
              m.make(f'NX Hero - {f} Turn Over',[here+[('COUNTER','nx_ResearchTurn',EQ,1),*w] for w in([('TIMER_EXPIRED','nx_TurnOver')],[('COUNTER_COUNTER','nx_Tech_Any',GT,'nx_TechBefore')],[('COUNTER','nx_Tech_Any',GE,len(TECH[f]))],first)],
                     [('SET_COUNTER','nx_ResearchTurn',0),('SET_MILLISECOND_TIMER','nx_TurnRest',float(rest))],every=5),
              # with no hero due, research gets a turn of its own after a rest in which the army is refilled
              m.make(f'NX Hero - {f} Own Turn',[here+[('COUNTER','nx_ResearchTurn',EQ,0),('COUNTER','nx_Hero',EQ,0),('TIMER_EXPIRED','nx_TurnRest'),('COUNTER','AI_Tech_Level',GE,2),('COUNTER','nx_HeroHere1',EQ,1),('COUNTER','nx_Tech_Any',LT,len(TECH[f])),*calm]],
                     [('SET_COUNTER','nx_ResearchTurn',1),('SET_COUNTER_TO_COUNTER','nx_TechBefore','nx_Tech_Any'),('SET_MILLISECOND_TIMER','nx_TurnOver',float(turn))],every=5),
              m.make(f'NX Hero - {f} Research Save',[[('COUNTER','nx_ResearchTurn',EQ,1),*calm]],[('SET_COUNTER','nx_Save',research)],sub=True),
              m.make(f'NX Hero - {f} No Save',[[('COUNTER','nx_Hero',EQ,0)]],[('SET_COUNTER_TO_COUNTER','nx_Save','nx_SaveMix'),('SET_COUNTER','nx_HeroRich',0)],sub=True))
    # Research, the Marketplace and second stables cost as much as a hero and would be bought first with the money he is waiting for.
    wait=('COUNTER','nx_Hero',EQ,0);n=0
    for m,only in((U,None),(c.faction('Rohan'),('a_BB - Stables 2','a_BB - Stables 3','a_BB - Archer Range 2'))):
        for s in list(m.scripts()):
            if (only is None and any(a[0] in('AI_PLAYER_BUILD_UPGRADE','BUILD_BASE_BUILDING') for a in m.actions(s))) or (only and s.label() in only):
                for g in groups(s):g.kids.append(m._leaf('Condition',wait))
                n+=1
    if n<20:raise ValueError(f'only {n} research and building scripts found')

from core import *
from build import feature
DOC='Mordor from minute 8: a Mumakil Pen, in place of a Slaughterhouse if the base is full, and Mumakil in pairs, a third when there is money; the first pair comes before the Witch-king, later ones after him. The brain keeps them at home until they are together and leads them'
ORDER=175                                 # after siege_buy, because what is saved for last wins, and after drummers
NEEDS=('mordor','siege_buy','swap_buildings','drummers')
PEN,BEAST,KING='MordorMumakilPen','MordorMumakil','MordorWitchKingOnFellBeast'
def apply(c,start=480.0,pair=2,most=3,rich=2500,trolls=3,room=100):
    P=feature('evil_plans');S=feature('swap_buildings');also=feature('warg_pack').also;own,money=P.own,P.money
    M=c.faction('Mordor');F='Mordor';A=c.lib('ai_attack_execution');due=('COUNTER','nx_Herd',EQ,1);t=f'nx_EvWait{PEN}'
    D=c.lib('ai_desires');D.add(D.make('NX Herd Init',ALWAYS,[('SET_COUNTER','nx_HerdRoom',0)],oneshot=True))      # for every faction, because they share some of the conditions below
    M.add(M.make('NX Herd Start',ALWAYS,[('SET_COUNTER','nx_Herd',0),('SET_COUNTER','nx_HadHerd',0),('SET_MILLISECOND_TIMER','nx_HerdTime',float(start))],oneshot=True,hard_only=True),
          M.make('NX Herd Seen',[P.here(F)+[own(GE,pair,BEAST)]],[('SET_COUNTER','nx_HadHerd',1)],oneshot=True,every=2,hard_only=True))
    # The money is kept together like that for the Witch-king (nx_EvKing: no trolls, catapults or heroes meanwhile). One Mumak takes 40 command points and
    # orcs are free and fill every point at once, so from the pen on nobody else is trained until there is room for the pair, unless the base is under attack.
    s=need(M,'NX Ev - Saving');s.kids+=leafs(M,'ScriptAction',[('SET_COUNTER','nx_Herd',0),('SET_COUNTER','nx_HerdRoom',0),('CALL_SUBROUTINE','NX Ev - Save Herd'),('CALL_SUBROUTINE','NX Ev - Save Herd Room')])
    want=[('TIMER_EXPIRED','nx_HerdTime'),own(LT,pair,BEAST),own(GE,1,'MordorTrollCage')]
    M.add(M.make('NX Ev - Save Herd',[want+[('COUNTER','nx_HadHerd',EQ,0),own(GE,trolls,'MordorMountainTroll')],want+[own(GE,1,KING)]],
                 [('SET_COUNTER','nx_Herd',1),('SET_COUNTER','nx_EvKing',1),('SET_COUNTER','nx_Save',1500)],sub=True),
          M.make('NX Ev - Save Herd Room',[[due,own(GE,1,PEN),('COUNTER','g_Attack_Command_Point_Available',LE,room),*S.CALM]],[('SET_COUNTER','nx_HerdRoom',1),('SET_COUNTER','nx_Save',20000)],sub=True))
    also(M,f'NX Ev - Build {PEN}',P.here(F)+[money(1200),('CAN_BUILD_AT_BASE',ME,S.SITE),('TIMER_EXPIRED',t),due,own(EQ,0,PEN)])
    S.rotate(c,F,'SlaughterHouseToPen','SlaughterHouse',PEN,1200,[[due,own(EQ,0,PEN),('TIMER_EXPIRED',t)]],keep=2,also=[('SET_MILLISECOND_TIMER',t,120.0)])
    HERD='Attack - Mumakil - Haradrim Team'
    P.tune(c,F,HERD,P.bc(c,'NX BC - Herd',[due,money(1500)],[('COUNTER','nx_EvKing',EQ,0),money(rich),own(GE,pair,BEAST),own(LT,most,BEAST)],[P.plan(2),money(1500),own(LT,pair,BEAST)]),112,most)
    P.rehook(c,F,HERD,['b_AIAttack - Join Attack Weakpoint - Cavalry','b_Defend Patrol Base Defense Nodes Resumable','b_AIAttack - Transport Load','b_Defense - Call for AntiArtillery'])
    # trolls without a drummer are half as strong, so one is trained whatever the money is kept for
    also(A,'NX BC - Drummers',ON+[('FLAG','AI_Attack_On',1),money(1300),due,own(EQ,0,'MordorDrummerTroll'),own(GE,2,'MordorMountainTroll')])
    gated=set()
    for lib in(M,c.SK[F]):
        for d in lib.teams():
            n,cond=d['teamName'][1],d.get('teamProductionCondition',(3,''))[1]
            if n in(HERD,'Attack - Soldier Team 4','NX Siege Spears','Attack - Drummer Troll') or n in('Hero - Gothmog','Hero - Nasgul') or cond in gated or not cond:continue
            if not any(d.get(f'teamUnitType{i}',(3,''))[1] not in('','<none>') for i in range(1,8)):continue
            found=[(l,x) for k,l in c.M.items() if not any(f.lower() in k for f in FAC if f!=F) for x in l.scripts() if x.label()==cond]      # some names exist in several libraries
            if not found:raise ValueError(f'{n}: no condition {cond}')
            gated.add(cond)
            for l,x in found:
                for g in groups(x):g.kids.append(l._leaf('Condition',('COUNTER','nx_HerdRoom',EQ,0)))
    c.say('Mordor trains these only when no Mumak waits for room:',sorted(gated))

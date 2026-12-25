from core import *
DOC='tear a base building down and put another on its plot: the mechanism (one swap at a time, never while enemies are in the base); other features call rotate()'
ORDER=12                                  # only installs the bookkeeping, so features that call rotate() may have any later ORDER
SITE='AI_CURRENT_CONSTRUCTION_SITE';TEAM='NX Sell Team'
# The script action "press a button" does nothing for Sell in this engine (Object::doCommandButton has no case for it), so the sale
# goes through the plot: name the building nearest the base centre, put it on a team of its own, name the building plot nearest that
# team (its own) and run SELL_BUILDING_ON_FOUNDATION, which calls the same BuildAssistant::sellObject as the player's Sell button:
# the building goes down over 3 s, half its price and all queued production are refunded.
# nx_Swap holds the number of the swap in progress and blocks the next one; the replacement goes up the second the plot is free, and
# nx_Swap stays at -1 for 45 s more, because a building under construction does not count as owned.
# Counters for telemetry: nx_Sold_<name>, nx_Built_<name>, nx_SwapLost (the plot was gone, or the money was, for 60 s).
SIDES=('Front','Back','Left','Right','Center')
CALM=[('COUNTER',f'g_Defense_MainBase_{s}_Threat - Hard',LT,5) for s in SIDES]
def own(cmp,n,what):return ('PLAYER_HAS_OBJECT_COMPARISON',ME,cmp,n,what)
def credits(n):return ('PLAYER_HAS_CREDITS',n,LE,ME)      # "n is at most the player's money"
def sell(c,f,what):
    """Actions that sell the `what` of faction f nearest its base centre. Only for buildings on a base plot: on anything else the engine crashes."""
    e._signatures().setdefault(('ScriptAction','SELL_BUILDING_ON_FOUNDATION'),(2,493,[(14,'s')],b''))   # template 493 in script_engine.cpp
    ref='SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER'
    return [(ref,what,ME,'AI Base Team','NX_SELL'),('UNIT_SET_TEAM','NX_SELL',TEAM),(ref,f'{f}BuildingFoundation',ME,TEAM,'NX_PLOT'),('SELL_BUILDING_ON_FOUNDATION','NX_PLOT')]
def built_upgrade(name):
    """Condition: this player finished researching `name`. True once per research (the engine drops the event when it is read)."""
    S=e._signatures()                      # not in the shipped scripts; template 69 in script_engine.cpp: player, upgrade
    S.setdefault(('Condition','PLAYER_BUILT_UPGRADE'),(4,69,[(11,'s'),(33,'s')],b''))
    return ('PLAYER_BUILT_UPGRADE',ME,name)
def rotate(c,f,name,old,build,price,when,keep=0,full=True,also=(),spare=300):
    """Faction f sells one `old` and builds `build` (costs `price`) on the plot, each time `when` (a list of OR groups) holds,
    it owns more than `keep` of `old` and the price is in the bank with `spare` left for what the AI buys during the teardown. full: only when no base plot is free.
    also: extra actions at the moment of the sale."""
    if not c.has('swap_buildings'):raise ValueError('rotate() needs the feature swap_buildings')
    c.swaps=getattr(c,'swaps',[]);c.swaps.append(name);k=len(c.swaps);m=c.faction(f)
    full=[('COUNTER','nx_PlotFree',EQ,0)] if full else []
    base=ON+[('SKIRMISH_PLAYER_FACTION',ME,f),('COUNTER','nx_Swap',EQ,0),('FLAG','nx_SwapReady',1),own(GT,keep,old),credits(price+spare),*full,*CALM]
    m.add(m.make(f'NX Swap {name} - Sell',[base+list(w) for w in when],
                 [('SET_COUNTER','nx_Swap',k),*sell(c,f,old),('INCREMENT_COUNTER',1,f'nx_Sold_{name}'),
                  ('SET_MILLISECOND_TIMER','nx_SwapGiveUp',60.0),*also],every=5,hard_only=True),
          m.make(f'NX Swap {name} - Build',[ON+[('SKIRMISH_PLAYER_FACTION',ME,f),('COUNTER','nx_Swap',EQ,k),('CAN_BUILD_AT_BASE',ME,SITE),credits(price)]],
                 [('BUILD_BASE_BUILDING',build,SITE,'NX_BUILT'),('SET_COUNTER','nx_Swap',-1),('SET_MILLISECOND_TIMER','nx_SwapRest',45.0),('INCREMENT_COUNTER',1,f'nx_Built_{name}')],every=1,hard_only=True))
def apply(c):
    I=c.lib('ai_initialize');ts=I.teams();I.set_teams(ts+[{**next(d for d in ts if d['teamName'][1]=='AI Sequencer'),'teamName':(3,TEAM)}])
    D=c.lib('ai_desires')
    D.add(D.make('NX Swap - Plot Free',[ON+[('CAN_BUILD_AT_BASE',ME,SITE)]],[('SET_COUNTER','nx_PlotFree',1)],els=[('SET_COUNTER','nx_PlotFree',0)],every=2,hard_only=True),
          # the opening places its buildings from scripts of its own; nothing is torn down in the first three minutes
          D.make('NX Swap - Start',ALWAYS,[('SET_COUNTER','nx_Swap',0),('SET_MILLISECOND_TIMER','nx_SwapStart',180.0)],oneshot=True,hard_only=True),
          D.make('NX Swap - Ready',[[('TIMER_EXPIRED','nx_SwapStart')]],[('SET_FLAG','nx_SwapReady',1)],oneshot=True,hard_only=True),
          D.make('NX Swap - Rested',[[('COUNTER','nx_Swap',EQ,-1),('TIMER_EXPIRED','nx_SwapRest')]],[('SET_COUNTER','nx_Swap',0)],every=2,hard_only=True),
          D.make('NX Swap - Give Up',[[('COUNTER','nx_Swap',GT,0),('TIMER_EXPIRED','nx_SwapGiveUp')]],
                 [('SET_COUNTER','nx_Swap',0),('INCREMENT_COUNTER',1,'nx_SwapLost')],every=5,hard_only=True))

"""Shared context for AI features: the decoded script libraries plus helpers to add and change scripts.
A feature is a file in features/ with DOC, ORDER, optional NEEDS, and apply(c, **params)."""
import sys,re,struct,pathlib
HERE=pathlib.Path(__file__).resolve().parent
import mapedit as e
LIB=HERE/'game/libraries';INI=HERE/'game/data/ini'
if not LIB.is_dir():raise SystemExit('no game files: run  python3 extract.py GAME_DIR  first')
FAC=['Rohan','Gondor','Isengard','Mordor']
ME,T,EN,AL,ALL="<This Player>","<This Team>","<This Player's Enemies>","<This Player's Allies>","<This Player's Allies incl Self>"
LT,LE,EQ,GE,GT,NE=range(6);ADD,SUB,MUL,DIV=range(4)
ON=[('FLAG','AI_On',1)];ALWAYS=[[('CONDITION_TRUE',)]]
class Ctx:
    def __init__(c,names):
        c.names=set(names);c.M={p.parent.name:e.Map(p) for p in LIB.glob('*/*.map')}
        c.SK={f:c.M[f'ai_{f.lower()}skirmish'] for f in FAC};c.markers={};c.trace='trace' in c.names;c.log=[]
    def has(c,name):return name in c.names
    def lib(c,name):return c.M[name]
    def faction(c,f):return c.M['ai_'+f.lower()]
    def mark(c,obj,team,x):
        """CREATE_OBJECT for an invisible object owned by this AI. Script variables are per player; other AIs can
        count these objects, which is the only way the scripts of two players can talk."""
        if c.markers.setdefault(obj,team)!=team:raise ValueError(obj)
        return ('CREATE_OBJECT',obj,team,(float(x),float(x),0.0),0)
    def say(c,*a):c.log.append(' '.join(map(str,a)))
def leafs(mp,kind,items):return [mp._leaf(kind,i) for i in items]
def read(mp,k):
    """(name, [params]) of a condition or action node"""
    r=e.m.R(k.head);r.u('I');name=mp.toc[r.u('I')>>8];return name,[e.m.parm(r)[1] for _ in range(r.u('I'))]
def edit_actions(mp,fn,only=None):
    """fn(name, params) -> None to keep, a tuple to replace, () to delete. Returns how many it changed."""
    n=0
    for s in mp.scripts():
        if only and s.label() not in only:continue
        for i,k in enumerate(s.kids):
            if k.name in('ScriptAction','ScriptActionFalse'):
                new=fn(*read(mp,k))
                if new is None:continue
                n+=1;s.kids[i]=None
                if new:s.kids[i]=mp._leaf('ScriptAction',new);s.kids[i].name=k.name
        s.kids=[k for k in s.kids if k is not None]
    return n
def need(mp,name):
    s=mp.find(name)
    if s is None:raise KeyError(name)
    return s
def groups(script):return [k for k in script.kids if k.name=='OrCondition']

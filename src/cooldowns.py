"""Local route completion records shared by manual, quick and scheduled launches."""
from contextlib import closing
from dataclasses import replace
from datetime import datetime,timedelta
from hashlib import sha256
import sqlite3
import daily
from plans import IncomeOnly

ROUTES={"income":"一咖舍收益","activity":"每日活跃奖励","coin":"硬币记 VI",
        **{"record:"+key:"录制 · "+title for key,title in daily.GROUPS.items()}}
MODES=("关闭","间隔分钟","每日定时")


def signature(route):
    if route not in ROUTES:
        raise ValueError("未知路线")
    if route.startswith("record:"):
        path=daily.ROOT/(route.split(":")[1]+".json")
        return sha256(path.read_bytes()).hexdigest() if path.is_file() else "missing"
    return route


def next_time(mode,value,stamp):
    if mode not in MODES or type(value)!=int:
        raise ValueError("冷却设置无效")
    if mode=="间隔分钟" and not 1<=value<=10080:
        raise ValueError("间隔需为 1–10080 分钟")
    if mode=="每日定时" and not 0<=value<1440:
        raise ValueError("请使用 24 小时制时间")
    if not stamp or mode=="关闭":
        return None
    last=datetime.fromisoformat(stamp)
    if mode=="间隔分钟":
        return last+timedelta(minutes=value)
    when=last.replace(hour=value//60,minute=value%60,second=0,microsecond=0)
    return when if when>last else when+timedelta(days=1)


class Cooldowns:
    def __init__(self,folder,now=datetime.now,*,account=""):
        self.account=account
        self.path=folder/"cooldowns.sqlite"
        self.now=now
        folder.mkdir(parents=True,exist_ok=True)
        with closing(self.connect()) as db,db:
            db.execute("CREATE TABLE IF NOT EXISTS routes (name TEXT PRIMARY KEY, mode TEXT, value INTEGER, stamp TEXT, identity TEXT)")

            db.execute("""CREATE TABLE IF NOT EXISTS account_runs (
                account TEXT, name TEXT, stamp TEXT, identity TEXT, PRIMARY KEY(account,name))""")

    def connect(self):
        return sqlite3.connect(self.path,timeout=2)

    def status(self,key):
        with closing(self.connect()) as db:
            row=db.execute("SELECT mode,value,stamp,identity FROM routes WHERE name=?",(key,)).fetchone()
            mode,value,stamp,identity=row or ("关闭",0,"","")
            if self.account:
                stamp,identity=db.execute("SELECT stamp,identity FROM account_runs WHERE account=? AND name=?",
                                           (self.account,key)).fetchone() or ("","")
        if stamp and signature(key)!=identity:
            stamp=""
        return mode,value,stamp,next_time(mode,value,stamp)

    def configure(self,keys,mode,value):
        next_time(mode,value,"")
        with closing(self.connect()) as db,db:
            for key in keys:
                if key not in ROUTES:
                    raise ValueError("未知路线")
                db.execute("""INSERT INTO routes VALUES(?,?,?,'','') ON CONFLICT(name)
                           DO UPDATE SET mode=excluded.mode,value=excluded.value""",(key,mode,value))

    def clear(self,keys):
        with closing(self.connect()) as db,db:
            if self.account:
                db.executemany("DELETE FROM account_runs WHERE account=? AND name=?",[(self.account,k) for k in keys])
                return
            db.executemany("UPDATE routes SET stamp='',identity='' WHERE name=?",[(k,) for k in keys])

    def complete(self,key,log,identity=None):
        identity=signature(key) if identity is None else identity
        stamp=self.now().isoformat(timespec="seconds")
        with closing(self.connect()) as db,db:
            if self.account:
                db.execute("INSERT OR REPLACE INTO account_runs VALUES(?,?,?,?)",(self.account,key,stamp,identity))
            else:
                db.execute("""INSERT INTO routes VALUES(?,'关闭',0,?,?) ON CONFLICT(name)
                       DO UPDATE SET stamp=excluded.stamp,identity=excluded.identity""",(key,stamp,identity))
        if self.status(key)[0]!="关闭":
            log("已记录路线完成 · "+ROUTES[key])

    def cooling(self,key,log):
        when=self.status(key)[3]
        if when and self.now()<when:
            log(f"路线冷却 · {ROUTES[key]} · {when:%m-%d %H:%M:%S} 后可执行")
            return True
        return False

    def prepare(self,plan,log):
        if plan.activity and plan.income and self.cooling("income",log):
            if isinstance(plan,IncomeOnly):
                return None
            plan=replace(plan,income=False)
        if isinstance(plan,IncomeOnly):
            return plan
        if (plan.travel or plan.enter or plan.rewards) and self.cooling("coin",log):
            plan=replace(plan,travel=False,enter=False,rewards=False)
        if plan.activity and self.cooling("activity",log):
            if plan.coin_first and not plan.income:
                plan=replace(plan,activity=False,claim_activity=False,mission_points=False,activity_last=False)
            elif plan.travel or plan.enter or plan.rewards:
                log("保留进本前活跃度核对，不因冷却跳过前置检查")
                plan=replace(plan,claim_activity=False,mission_points=False,defer_activity=False)
            elif plan.income:
                return IncomeOnly(timeout=plan.timeout,stage_waits=plan.stage_waits,stage_retries=plan.stage_retries)
            else:
                return None
        return plan if plan.enabled() else None


def route_scopes(prefs):
    from tasktree import walk
    result={"全部路线":set(ROUTES)}
    for name,plan in prefs.plans.items():
        keys=set()
        if plan.activity:
            keys.add("activity")
            if plan.income:
                keys.add("income")
        if plan.travel or plan.enter or plan.rewards:
            keys.add("coin")
        result["配置 · "+name]=keys
    for name in prefs.trees:
        stack=[name]
        seen=set()
        keys=set()
        while stack:
            node=stack.pop()
            if node in seen:
                continue
            seen.add(node)
            for _,item,active in walk(prefs.trees.get(node,[])):
                if not active:
                    continue
                if item.kind=="link":
                    stack.append(item.name)
                elif item.kind=="record":
                    keys.add("record:"+item.name)
                elif item.kind=="profile":
                    keys.update(result.get("配置 · "+item.name,()))
        result["计划 · "+name]=keys
    return result

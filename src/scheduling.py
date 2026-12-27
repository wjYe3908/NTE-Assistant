"""Local plan editor and minute-based scheduling. No background service."""
from dataclasses import dataclass,replace
from datetime import datetime,timedelta
import sqlite3
from contextlib import closing
from daily import GROUPS
from plans import Plan,valid_name

WEEK="一二三四五六日"


@dataclass(frozen=True)
class Timer:
    profile: str
    hour: int
    minute: int
    days: str
    preview: bool = True
    enabled: bool = True
    kind: str = "profile"
    once: str = ""
    skip: str = ""
    grace: int = 0

    def __post_init__(self):
        valid_name(self.profile)
        if self.kind not in ("tree","profile") or type(self.grace)!=int or self.grace not in (0,5,15,30):
            raise ValueError("定时任务类型或补跑时间无效")
        for day in (self.once,self.skip):
            if not isinstance(day,str) or day and datetime.strptime(day,"%Y-%m-%d").date().isoformat()!=day:
                raise ValueError("日期请填写 YYYY-MM-DD")
        if type(self.hour)!=int or not 0<=self.hour<24 or type(self.minute)!=int or not 0<=self.minute<60:
            raise ValueError("请使用 24 小时制时间")
        if not isinstance(self.days,str) or not self.days or any(k not in "0123456" for k in self.days):
            raise ValueError("请至少选择一天")
        if type(self.preview)!=bool or type(self.enabled)!=bool:
            raise ValueError("模式无效")

    @property
    def time(self):
        return f"{self.hour:02d}:{self.minute:02d}"

    @property
    def repeat(self):
        if self.once:
            return self.once
        return {"0123456":"每天","01234":"工作日","56":"周末"}.get(
            self.days,"周"+"、".join(WEEK[int(i)] for i in self.days))

    def matches(self,when):
        day=when.date().isoformat()
        return self.enabled and self.skip!=day and (self.once==day if self.once else str(when.weekday()) in self.days)

    def next_time(self,now):
        if not self.enabled:
            return None
        if self.once:
            when=datetime.fromisoformat(self.once).replace(hour=self.hour,minute=self.minute)
            return when if when>now and self.matches(when) else None
        for n in range(15):
            when=(now+timedelta(days=n)).replace(hour=self.hour,minute=self.minute,second=0,microsecond=0)
            if when>now and self.matches(when):
                return when


class Timetable:
    """Claims are persisted before sending any task, including across app instances."""
    def __init__(self,folder):
        self.path=folder/"timers.sqlite"
        folder.mkdir(parents=True,exist_ok=True)
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            # Legacy clients ignore date restrictions. Keep new jobs out of their polling table.
            if not db.execute("PRAGMA table_info(jobs)").fetchall() and db.execute("PRAGMA table_info(timer)").fetchall():
                db.execute("ALTER TABLE timer RENAME TO jobs")
            db.execute("""CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,profile TEXT,hour INTEGER,minute INTEGER,
                days TEXT,preview INTEGER,enabled INTEGER,last TEXT DEFAULT '',result TEXT DEFAULT '')""")
            existing={row[1] for row in db.execute("PRAGMA table_info(jobs)")}
            for col,definition in (("kind","TEXT DEFAULT 'profile'"),("once_day","TEXT DEFAULT ''"),
                                   ("skip_day","TEXT DEFAULT ''"),("grace","INTEGER DEFAULT 0"),("edited","TEXT DEFAULT ''")):
                if col not in existing:
                    db.execute(f"ALTER TABLE jobs ADD COLUMN {col} {definition}")
            db.execute("CREATE TABLE IF NOT EXISTS slots (minute TEXT PRIMARY KEY)")

    def connect(self):
        return sqlite3.connect(self.path,timeout=.5)

    def _rows(self,db):
        for i,p,h,m,d,v,e,last,result,kind,once,skip,grace,edited in db.execute(
                "SELECT id,profile,hour,minute,days,preview,enabled,last,result,kind,once_day,skip_day,grace,edited FROM jobs ORDER BY hour,minute,id"):
            yield i,Timer(p,h,m,d,bool(v),bool(e),kind,once,skip,grace),last,result,edited

    def entries(self):
        with closing(self.connect()) as db:
            return [(i,t,last,result) for i,t,last,result,_ in self._rows(db)]

    def store(self,item,ident=None,*,now=None):
        with closing(self.connect()) as db, db:
            args=(item.profile,item.hour,item.minute,item.days,item.preview,item.enabled,item.kind,item.once,
                  item.skip,item.grace,(now or datetime.now()).strftime("%Y-%m-%d %H:%M"))
            if ident is None:
                return db.execute("""INSERT INTO jobs(profile,hour,minute,days,preview,enabled,kind,once_day,skip_day,grace,edited)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?)""",args).lastrowid
            db.execute("""UPDATE jobs SET profile=?,hour=?,minute=?,days=?,preview=?,enabled=?,kind=?,
                once_day=?,skip_day=?,grace=?,edited=? WHERE id=?""",(*args,ident))
            return ident

    def delete(self,ident):
        with closing(self.connect()) as db,db:
            db.execute("DELETE FROM jobs WHERE id=?",(ident,))

    def rename(self,old,new,kind="profile"):
        with closing(self.connect()) as db,db:
            db.execute("UPDATE jobs SET profile=? WHERE profile=? AND kind=?",(new,old,kind))

    def upcoming(self,now):
        rows=[]
        for ident,item,_,_ in self.entries():
            for offset in range(7):
                when=(now+timedelta(days=offset)).replace(hour=item.hour,minute=item.minute,second=0,microsecond=0)
                if when>now and item.matches(when):
                    rows.append((when,ident,item))
        seen=set()
        for when,ident,item in sorted(rows):
            yield when,ident,item,when in seen
            seen.add(when)

    def poll(self,now,dispatch,previous=None):
        now=now.replace(second=0,microsecond=0)
        stamp=now.strftime("%Y-%m-%d %H:%M")
        events=[]
        with closing(self.connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            due=[]
            for i,item,last,_,edited in self._rows(db):
                when=now.replace(hour=item.hour,minute=item.minute)
                target=when.strftime("%Y-%m-%d %H:%M")
                if not item.matches(when) or last>=target or when>now:
                    continue
                if when!=now and (previous is None or previous>=when or edited>=target or
                                  now-when>timedelta(minutes=item.grace)):
                    continue
                due.append((now-when,i,item,target))
            if not due:
                return events
            due.sort()
            claimed=db.execute("INSERT OR IGNORE INTO slots VALUES(?)",(stamp,)).rowcount
            db.execute("DELETE FROM slots WHERE minute<?",((now-timedelta(days=30)).strftime("%Y-%m-%d %H:%M"),))
            for _,i,item,target in due:
                db.execute("UPDATE jobs SET last=?,result=?,enabled=? WHERE id=?",
                           (target,"已占用时间段",not item.once,i))
        for delay,i,item,target in due:
            if claimed:
                claimed=False
                try:
                    if item.kind=="tree":
                        result=dispatch(item.profile,item.preview,"tree")
                    else:
                        result=dispatch(item.profile,item.preview)
                    if delay:
                        result="补跑 · "+result
                except Exception as exc:
                    result="启动失败 · "+str(exc)
            else:
                result="跳过 · 同一分钟已有计划"
            with closing(self.connect()) as db,db:
                db.execute("UPDATE jobs SET result=? WHERE id=? AND last=?",(result,i,target))
            events.append((item.profile,result))
        return events


@dataclass(frozen=True)
class Rules:
    reserve: int | None = None
    timeout: int | None = None
    days: str = "0123456"

    def __post_init__(self):
        if self.reserve is not None and (type(self.reserve)!=int or not 0<=self.reserve<=320):
            raise ValueError("保留像素应为 0–320 的整数")
        if self.timeout is not None and (type(self.timeout)!=int or not 5<=self.timeout<=90):
            raise ValueError("页面等待应为 5–90 秒")
        if not isinstance(self.days,str) or not self.days or any(c not in "0123456" for c in self.days):
            raise ValueError("请至少选择一个执行日")

    def inherit(self,parent):
        # Weekday gates are checked separately before descending into a branch.
        limits=[v for v in (self.reserve,parent.reserve) if v is not None]
        return Rules(max(limits,default=None),self.timeout or parent.timeout,self.days)

    def apply(self,plan):
        return replace(plan,reserve=max(plan.reserve,self.reserve or 0),timeout=self.timeout or plan.timeout)

    @property
    def summary(self):
        parts=[]
        if self.days!="0123456":
            parts.append("周"+"".join(WEEK[int(c)] for c in self.days))
        if self.reserve is not None:
            parts.append(f"预留 ≥ {self.reserve}")
        if self.timeout is not None:
            parts.append(f"等待 {self.timeout} 秒")
        return " · ".join(parts)


@dataclass(frozen=True)
class Item:
    kind: str
    name: str
    enabled: bool=True
    children: tuple=()
    repeat: int=1
    rules: Rules=Rules()

    def __post_init__(self):
        valid_name(self.name)
        if not isinstance(self.rules,Rules):
            object.__setattr__(self,"rules",Rules(**self.rules))
        if type(self.enabled)!=bool or self.kind not in ("profile","record","group","link"):
            raise ValueError("任务类型或状态无效")
        if type(self.repeat)!=int or not 1<=self.repeat<=10:
            raise ValueError("分组次数应为 1–10")
        if self.kind!="group" and (self.children or self.repeat!=1):
            raise ValueError("只有分组可以包含子任务或设置次数")
        object.__setattr__(self,"children",tuple(c if isinstance(c,Item) else Item(**c) for c in self.children))
        if self.kind=="record" and self.name not in GROUPS:
            raise ValueError("录制任务无效")

    @property
    def title(self):
        return GROUPS[self.name] if self.kind=="record" else self.name


def compile_order(items,profiles,start=0):
    active=[x for x in items[start:] if x.enabled]
    if not active:
        raise ValueError("请添加并启用至少一个任务")
    recordings=[]
    plan=None
    for i,item in enumerate(active):
        if item.kind=="record":
            recordings.append(item.name)
        else:
            if i!=len(active)-1:
                raise ValueError("内置流程可能需要手动接管，请将它放在最后。")
            plan=profiles.get(item.name)
            if not isinstance(plan,Plan) or not plan.enabled():
                raise ValueError("配置不存在或没有启用任务")
            plan=item.rules.apply(plan)
    return recordings,plan


class Sequence:
    def __init__(self,items=()):
        self.items=list(items)
        self.undo_stack=[]

    def change(self,action,index,item=None):
        updated=self.items.copy()
        if action=="undo":
            if self.undo_stack:
                self.items=self.undo_stack.pop()
            return min(index,len(self.items)-1)
        if action=="insert":
            if not isinstance(item,Item):
                raise ValueError("请选择任务")
            index=index+1 if index>=0 else len(updated)
            updated.insert(index,item)
        elif not 0<=index<len(updated):
            return -1
        elif action=="delete":
            updated.pop(index)
            index=min(index,len(updated)-1)
        elif action=="toggle":
            updated[index]=replace(updated[index],enabled=not updated[index].enabled)
        elif action=="copy":
            updated.insert(index+1,updated[index])
            index+=1
        elif action in ("up","down"):
            dest=index+(-1 if action=="up" else 1)
            if not 0<=dest<len(updated):
                return index
            updated.insert(dest,updated.pop(index))
            index=dest
        else:
            raise ValueError("未知编辑命令")
        self.undo_stack=(self.undo_stack+[self.items])[-30:]
        self.items=updated
        return index

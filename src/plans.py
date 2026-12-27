"""Local, data-only task configurations and bounded run history."""
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from pathlib import Path
import json
import os
import re
import tempfile

STRETCH=("等比填充","等比适应","填充","原始尺寸")


@dataclass(frozen=True)
class Wallpaper:
    path: str=""
    opacity: int=35
    stretch: str=STRETCH[0]
    rotation: int=0
    focus: tuple=(50,50)

    def __post_init__(self):
        if not isinstance(self.path,str) or len(self.path)>1024 or not self.path.isprintable():
            raise ValueError("背景路径无效")
        if self.stretch not in STRETCH or type(self.opacity)!=int or not 0<=self.opacity<=100:
            raise ValueError("背景显示设置无效")
        if type(self.rotation)!=int or self.rotation not in (0,90,180,270):
            raise ValueError("旋转角度无效")
        if not isinstance(self.focus,(list,tuple)) or len(self.focus)!=2 or any(
                type(v)!=int or not 0<=v<=100 for v in self.focus):
            raise ValueError("背景定位无效")
        object.__setattr__(self,"focus",tuple(self.focus))


@dataclass(frozen=True)
class Display:
    corner: str="左下"
    opacity: int=85
    size: int=0
    rows: int=4
    linger: int=4
    dock: bool=False
    layout: tuple=()
    background: str="#182331"
    heading: str="#a8c7fa"
    text: str="#f1f5fb"
    border: bool=False
    elapsed: bool=False
    resolution: bool=False
    stage: bool=False

    def __post_init__(self):
        if self.corner not in ("左下","右下","左上","右上") or type(self.dock)!=bool:
            raise ValueError("日志位置无效")
        if not isinstance(self.layout,(list,tuple)) or len(self.layout) not in (0,4):
            raise ValueError("日志布局无效")
        if self.layout:
            if any(type(i)!=int or not 0<=i<=10000 for i in self.layout):
                raise ValueError("日志布局坐标无效")
            x,y,w,h=self.layout
            if not w or not h or x+w>10000 or y+h>10000:
                raise ValueError("日志布局超出范围")
            object.__setattr__(self,"layout",tuple(self.layout))
        else:
            object.__setattr__(self,"layout",())
        if any(type(v)!=bool for v in (self.border,self.elapsed,self.resolution,self.stage)):
            raise ValueError("日志显示选项无效")
        if any(not isinstance(c,str) or not re.fullmatch("#[0-9A-Fa-f]{6}",c)
                                        for c in (self.background,self.heading,self.text)):
            raise ValueError("日志配色无效")
        for value,choices in ((self.opacity,range(35,101,5)),(self.size,(0,12,14,16,18,20,22)),
                              (self.rows,(2,3,4,5,6)),(self.linger,(0,2,4,8,15))):
            if type(value)!=int or value not in choices:
                raise ValueError("日志外观参数无效")


@dataclass(frozen=True)
class Triggers:
    stage: bool=False
    gift: bool=False
    activity: bool=True
    balance: bool=True
    battle: bool=True
    interval: int=400

    def __post_init__(self):
        if type(self.interval)!=int or self.interval not in (250,400,800):
            raise ValueError("识别间隔无效")
        if any(type(v)!=bool for k,v in asdict(self).items() if k!="interval"):
            raise ValueError("触发规则开关无效")

    @property
    def interactive(self):
        return self.stage or self.gift


EVENTS = {"已结束":"任务结束","待接管":"需要接管","异常":"执行异常","超时":"识别超时",
          "已跳过":"任务跳过","已停止":"任务停止","预览":"识别预览","定时跳过":"定时跳过"}


@dataclass(frozen=True)
class Notifications:
    enabled: bool=False
    summary: bool=True
    sound: bool=False
    events: tuple=("待接管","异常","超时","定时跳过")

    def __post_init__(self):
        if any(type(v)!=bool for v in (self.enabled,self.summary,self.sound)):
            raise ValueError("通知开关无效")
        if not isinstance(self.events,(tuple,list)) or any(not isinstance(k,str) or k not in EVENTS for k in self.events):
            raise ValueError("通知事件无效")
        object.__setattr__(self,"events",tuple(k for k in EVENTS if k in self.events))

    def accepts(self,event):
        return self.enabled and event in EVENTS and (not self.events or event in self.events)


FINISH = ("停留当前页","打开运行日志","查看执行记录")
STEPS = ("activity", "travel", "enter", "rewards")
PAYOUTS=("手动确认","普通 40","双倍 80","优先双倍")


ZHENHONG = "真红 3 号位"
ROTATIONS = {
    ZHENHONG: ("E","普攻"),
    "技能与普攻": ("E","普攻","普攻","Q","普攻","普攻","普攻","普攻"),
    "仅普攻": ("普攻",)*8,
    "保留 Q": ("E",)+("普攻",)*7,
}


@dataclass(frozen=True)
class Plan:
    activity: bool = True
    travel: bool = True
    enter: bool = True
    rewards: bool = True
    reserve: int = 0
    timeout: int = 14
    claim_activity: bool = False
    approach: bool = False
    combat: bool = False
    souvenir: bool = False
    finish: str = FINISH[0]
    payout: str = PAYOUTS[0]
    rounds: int = 1
    leave: bool = False
    defer_activity: bool = False
    activity_last: bool = False
    mission_points: bool = False
    income: bool = False
    rotation: str = "技能与普攻"
    walk: int = 3
    duration: int = 90
    combo: tuple = ROTATIONS["技能与普攻"]
    e_interval: int = 0
    q_interval: int = 0
    attack_limit: int = 120
    account: str = ""
    wait_sources: tuple = ("","","","")
    stage_waits: tuple = (0,0,0,0)
    stage_retries: tuple = (0,0,0,0)
    reselect_tabs: tuple = (False,False)

    def __post_init__(self):
        if not isinstance(self.account,str) or (self.account and not re.fullmatch("[0-9a-f]{64}",self.account)):
            raise ValueError("账号标识无效")
        for field,size,allowed in (("wait_sources",4,lambda v:isinstance(v,str) and len(v)<=24 and v.isprintable() and v==v.strip()),
                                   ("stage_waits",4,lambda v:type(v)==int and (v==0 or 5<=v<=90)),
                                   ("stage_retries",4,lambda v:type(v)==int and 0<=v<=2),
                                   ("reselect_tabs",2,lambda v:type(v)==bool)):
            values=getattr(self,field)
            if not isinstance(values,(list,tuple)) or len(values)!=size or not all(map(allowed,values)):
                raise ValueError("阶段等待或重试设置无效")
            object.__setattr__(self,field,tuple(values))
        if not isinstance(self.rotation,str) or self.rotation not in (*ROTATIONS,"自定义"):
            raise ValueError("请选择可用的战斗策略")
        if (not isinstance(self.combo,(list,tuple)) or not 1<=len(self.combo)<=16 or
                any(k not in ("普攻","E","Q") for k in self.combo)):
            raise ValueError("连招限 1–16 个动作，只支持普攻、E 和 Q")
        object.__setattr__(self,"combo",tuple(self.combo))
        for key,low,high,title in (("walk",0,3,"接近步数"),("duration",5,90,"战斗时限"),
                                   ("e_interval",0,90,"E 间隔"),("q_interval",0,90,"Q 间隔"),
                                   ("attack_limit",1,120,"动作上限")):
            value=getattr(self,key)
            if type(value)!=int or not low<=value<=high:
                raise ValueError(f"{title}应为 {low}–{high} 的整数")
        if self.payout not in PAYOUTS:
            raise ValueError("领取策略无效")
        if type(self.rounds)!=int or not 1<=self.rounds<=9 or type(self.leave)!=bool:
            raise ValueError("挑战次数或退出设置无效")
        if self.finish not in FINISH:
            raise ValueError("完成后操作无效")
        if any(type(getattr(self, key)) is not bool for key in (*STEPS,"income","mission_points","defer_activity","activity_last","claim_activity","approach","combat","souvenir")):
            raise ValueError("任务开关无效")
        if type(self.reserve) is not int or not 0 <= self.reserve <= 320:
            raise ValueError("保留像素应为 0–320 的整数")
        if type(self.timeout) is not int or not 5 <= self.timeout <= 90:
            raise ValueError("等待时间应为 5–90 秒")

    @property
    def rotation_keys(self):
        return ROTATIONS.get(self.rotation,self.combo)

    @property
    def combat_summary(self):
        if self.rotation==ZHENHONG:
            from combat import ZHENHONG_WALK_SECONDS
            return f"{ZHENHONG} · 前进 {ZHENHONG_WALK_SECONDS} 秒 · E 一次后持续普攻 · {self.duration} 秒 / {self.attack_limit} 次"
        return f"{self.rotation} · 接近 {self.walk} 步 · {self.duration} 秒 / {self.attack_limit} 次"

    @property
    def auto_payout(self):
        return self.payout!=PAYOUTS[0] and self.enter and self.rewards and self.souvenir

    @property
    def threshold(self):
        return (80 if self.auto_payout and self.payout=="双倍 80" else 40) + self.reserve

    def price(self,amount):
        if not self.auto_payout or type(amount)!=int or not self.threshold<=amount<=360:
            return 0
        if self.payout!="普通 40" and amount-self.reserve>=80:
            return 80
        return 40

    def prices(self,amount):
        costs=[]
        for _ in range(self.rounds):
            cost=self.price(amount)
            if not cost:
                break
            costs.append(cost)
            amount-=cost
        return tuple(costs)

    @property
    def can_defer(self):
        return self.defer_activity and self.activity and self.travel and self.auto_payout and self.leave

    @property
    def coin_first(self):
        return self.activity_last and self.activity and self.auto_payout and self.leave

    @property
    def order(self):
        return (*STEPS[1:],STEPS[0]) if self.coin_first else STEPS

    @property
    def payout_summary(self):
        return (f"{self.payout} · 最多 {self.rounds} 局 · "+
                ("尝试退出" if self.leave else "手动退出")+(" · 退出后查活跃" if self.coin_first else " · 未满先打再复查" if self.can_defer else "")) if self.auto_payout else "手动确认"

    def wait_seconds(self,stage):
        return self.stage_waits[stage] or self.timeout

    @property
    def wait_summary(self):
        names=("活跃","导航","进本","结算")
        return "、".join(f"{names[i]} {self.wait_seconds(i)} 秒 × {1+self.stage_retries[i]}"+
                       ("（可重选）" if i<2 and self.reselect_tabs[i] and self.stage_retries[i] else "")
                       for i,key in enumerate(STEPS) if getattr(self,key) and
                       (self.stage_waits[i] or self.stage_retries[i]))

    def starting_at(self, key):
        return replace(self, **{k: False for k in self.order[:self.order.index(key)]})

    def enabled(self):
        return [k for k in self.order if getattr(self, k)]


@dataclass(frozen=True)
class IncomeOnly(Plan):
    travel: bool=False
    enter: bool=False
    rewards: bool=False
    income: bool=True


SOLO_FIELDS = {
    "activity": ("timeout", "mission_points", "claim_activity"),
    "travel": ("timeout", "reserve"),
    "enter": ("timeout", "reserve", "approach", "combat","rotation","walk","duration"),
    "rewards": ("timeout", "souvenir"),
}


def solo_plan(stage, options):
    if not isinstance(options, dict) or set(options).difference(SOLO_FIELDS[stage]):
        raise ValueError("独立任务包含不适用的设置")
    flags = {name: name == stage for name in STEPS}
    # Combat requires entry in the same run. Never enable souvenir movement here.
    if stage == "enter" and options.get("combat"):
        flags["rewards"] = True
    return Plan(**flags, **options)


# Nine normal claims cover even a full 360-point balance.
DAILY_CHAIN = Plan(rotation=ZHENHONG,approach=True,combat=True,souvenir=True,
                   payout="普通 40",rounds=9,leave=True,activity_last=True,
                   mission_points=True,claim_activity=True,timeout=30,stage_waits=(30,50,50,35))
DEFAULTS = {"每日一条龙": DAILY_CHAIN, "仅检查活跃度": Plan(travel=False, enter=False, rewards=False)}
ROOT = Path(os.getenv("LOCALAPPDATA", Path.home())) / "CoffeeAssistant"


def valid_name(name):
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 24 or not name.isprintable():
        raise ValueError("名称需为 1–24 个可显示字符")
    return name.strip()


@dataclass(frozen=True)
class WaitPreset:
    seconds: int=14
    retries: int=0
    reselect: bool=False

    def __post_init__(self):
        if type(self.seconds)!=int or not 5<=self.seconds<=90:
            raise ValueError("等待时间应为 5–90 秒")
        if type(self.retries)!=int or not 0<=self.retries<=2:
            raise ValueError("重试次数应为 0–2 次")
        if type(self.reselect)!=bool or (self.reselect and not self.retries):
            raise ValueError("重选标签需要至少一次重试")


def resolve_presets(plan,library):
    # Keep effective values in each profile for standalone exports and detached links.
    waits=list(plan.stage_waits)
    retries=list(plan.stage_retries)
    tabs=list(plan.reselect_tabs)
    for n,name in enumerate(plan.wait_sources):
        if not name:
            continue
        if name not in library:
            raise ValueError("找不到共享方案 "+name)
        item=library[name]
        waits[n]=item.seconds
        retries[n]=item.retries
        if n<2:
            tabs[n]=item.reselect
    return replace(plan,stage_waits=waits,stage_retries=retries,reselect_tabs=tabs)


def unlinked(plan):
    return replace(plan,wait_sources=("",)*4)


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf8", dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        json.dump(data, f, ensure_ascii=False, indent=2)
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


class Preferences:
    def __init__(self, folder=None):
        self.path = (folder or ROOT) / "dashboard.json"
        self.plans = dict(DEFAULTS)
        self.wait_library={}
        self.accounts={}
        self.current = next(iter(DEFAULTS))
        self.launcher=""
        self.banner=""
        self.wallpaper=Wallpaper()
        self.tray=False
        self.collapsed=[]
        self.overlay = True
        self.compact = False
        self.warning = ""
        self.active_tree = "默认计划"
        self.trees = {self.active_tree: []}
        self.rules = {}
        from hotkeys import validated
        self.keys=validated({})
        self.display=Display()
        self.notifications=Notifications()
        self.triggers=Triggers()
        self.quick_rules={}
        self.solo={key:{} for key in SOLO_FIELDS}
        self.pinned=[]
        self.recent=[]
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text("utf8"))
                profiles = {valid_name(k): Plan(**v) for k, v in data["plans"].items()}
                if not profiles or data["current"] not in profiles:
                    raise ValueError
                if any(type(data[k]) is not bool for k in ("overlay", "compact")):
                    raise ValueError
                from scheduling import Item,Rules
                from tasktree import validate
                raw=data.get("trees",{"默认计划":data.get("sequence",[])})
                trees={valid_name(k):[Item(**item) for item in v] for k,v in raw.items()}
                active=data.get("active_tree","默认计划")
                if active not in trees:
                    raise ValueError
                validate(trees)
                self.rules={k:Rules(**v) for k,v in data.get("rules",{}).items() if k in trees}
                for k,v in data.get("quick_rules",{}).items():
                    if k in ("activity","travel") and isinstance(v,dict):
                        try:
                            self.quick_rules[k]=Rules(reserve=v.get("reserve"),timeout=v.get("timeout"))
                        except ValueError:
                            pass
                solo=data.get("solo",{})
                for stage in SOLO_FIELDS:
                    try:
                        options=solo.get(stage,{}) if isinstance(solo,dict) else None
                        solo_plan(stage,options)
                        self.solo[stage]=options
                    except (TypeError,ValueError):
                        self.warning="独立任务设置无效，已重置对应卡片。"
                for field in ("pinned","recent"):
                    values=data.get(field,[])
                    if isinstance(values,list):
                        setattr(self,field,list(dict.fromkeys(v for v in values if isinstance(v,str)))[:50])
                try:
                    self.triggers=Triggers(**data.get("triggers",{}))
                except (TypeError,ValueError):
                    self.warning="实时触发规则无效，已恢复为只提示。"
                try:
                    self.notifications=Notifications(**data.get("notifications",{}))
                except (TypeError,ValueError):
                    self.warning="通知设置无效，已关闭通知。"
                try:
                    self.display=Display(**data.get("display",{}))
                except (TypeError,ValueError):
                    self.warning="日志外观无效，已恢复默认。"
                try:
                    self.keys=validated(data.get("keys",{}),profiles)
                except ValueError:
                    self.warning="快捷键设置无效，已恢复默认。"
                try:
                    self.wallpaper=Wallpaper(**data.get("wallpaper",{}))
                except (TypeError,ValueError):
                    self.wallpaper=Wallpaper()
                self.tray=data.get("tray") is True
                groups=data.get("collapsed",[])
                if isinstance(groups,list):
                    self.collapsed=[k for k in ("全自动","辅助工具") if k in groups]
                for field in ("launcher","banner"):
                    value=data.get(field,"")
                    if isinstance(value,str) and len(value)<=1024 and value.isprintable():
                        setattr(self,field,value)
                self.trees,self.active_tree=trees,active
                try:
                    library={valid_name(k):WaitPreset(**v) for k,v in data.get("wait_library",{}).items()}
                    profiles={k:resolve_presets(v,library) for k,v in profiles.items()}
                    self.wait_library=library
                except (ValueError,TypeError,AttributeError):
                    profiles={k:unlinked(v) for k,v in profiles.items()}
                    self.warning="共享方案损坏或缺失，已解除引用并保留各配置的等待参数。"
                try:
                    self.accounts={key:valid_name(alias) for key,alias in data.get("accounts",{}).items()
                                   if re.fullmatch("[0-9a-f]{64}",key)}
                except (TypeError,ValueError,AttributeError):
                    self.warning="账号列表异常，仍保留各配置的 UID 校验。"
                self.plans, self.current = profiles, data["current"]
                self.overlay, self.compact = data["overlay"], data["compact"]
            except (OSError, TypeError, KeyError, ValueError, AttributeError, RecursionError):
                self.warning = "本地配置无法读取，已使用默认设置。"

    @property
    def sequence(self):
        return self.trees[self.active_tree]

    @sequence.setter
    def sequence(self,value):
        self.trees[self.active_tree]=value

    def save(self):
        save_json(self.path, dict(accounts=self.accounts,wait_library={k:asdict(v) for k,v in self.wait_library.items()},
                                  plans={k: asdict(v) for k,v in self.plans.items()},
                                  rules={k:asdict(v) for k,v in self.rules.items()},notifications=asdict(self.notifications),
                                  quick_rules={k:asdict(v) for k,v in self.quick_rules.items()},solo=self.solo,
                                  launcher=self.launcher,banner=self.banner,tray=self.tray,collapsed=self.collapsed,wallpaper=asdict(self.wallpaper),
                                  keys=self.keys,display=asdict(self.display),triggers=asdict(self.triggers),pinned=self.pinned,recent=self.recent,
                                  current=self.current, active_tree=self.active_tree,
                                  trees={k:[asdict(i) for i in v] for k,v in self.trees.items()},
                                  overlay=self.overlay, compact=self.compact))

    @property
    def plan(self):
        return self.plans[self.current]

    def change(self, **options):
        self.plans[self.current] = replace(self.plan, **options)

    def set_waits(self,library,changes):
        plans=dict(self.plans)
        plans[self.current]=replace(self.plan,**changes)
        updated={name:resolve_presets(plan,library) for name,plan in plans.items()}
        self.plans=updated
        self.wait_library=dict(library)

    def update_shortcuts(self,kind,old,new=None):
        key=kind+":"+old
        if kind=="profile" and key in self.keys:
            binding=self.keys.pop(key)
            if new:
                self.keys["profile:"+new]=binding
        for field in ("pinned","recent"):
            keys=getattr(self,field)
            changed=[kind+":"+new if v==key else v for v in keys if new or v!=key]
            setattr(self,field,list(dict.fromkeys(changed)))

    def edit(self, command, name=None):
        from tasktree import walk,rename_nodes
        if command == "删除":
            if len(self.plans) <= 1:
                raise ValueError("至少保留一份配置")
            if any(i.kind=="profile" and i.name==self.current for items in self.trees.values() for _,i,_ in walk(items)):
                raise ValueError("请先从任务计划中移除此配置。")
            self.update_shortcuts("profile",self.current)
            del self.plans[self.current]
            self.current = next(iter(self.plans))
            return
        name = valid_name(name)
        if name in self.plans:
            raise ValueError("配置名称已存在")
        if command == "重命名":
            self.update_shortcuts("profile",self.current,name)
            self.trees = {k:rename_nodes(v,"profile",self.current,name) for k,v in self.trees.items()}
            self.plans = {name if k == self.current else k:v for k,v in self.plans.items()}
        elif command in ("新建", "复制"):
            self.plans[name] = Plan() if command == "新建" else self.plan
        else:
            raise ValueError("未知配置操作")
        self.current = name


class History:
    def __init__(self, folder=None):
        self.path = (folder or ROOT) / "runs.json"
        self.rows = []
        try:
            rows = json.loads(self.path.read_text("utf8"))
            self.rows = [row for row in rows if isinstance(row, dict)
                         and all(isinstance(row.get(k), str) for k in ("time","task","log"))][:50]
        except (OSError, ValueError, TypeError):
            pass

    def search(self,query="",status="全部",date="",profile=None):
        key=query.casefold().strip()
        return [row for row in self.rows if row["time"].startswith(date)
                and (profile is None or row.get("profile")==profile)
                and (status=="全部" or row.get("status","旧记录")==status)
                and key in (row["task"]+" "+row["log"]).casefold()]

    def record(self, task, lines, status="已结束", seconds=0,profile=None,images=None):
        row = dict(time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),task=task,status=status,seconds=round(seconds,1),
                   log="\n".join(lines[-100:])[-12000:])
        if profile is not None:
            row["profile"]=profile
        if images:
            row["images"]=images
        self.rows = [row, *self.rows[:49]]
        save_json(self.path, self.rows)

def export_profile(path,name,plan):
    save_json(path,{"format":"NTE-Assistant/profile/1","name":valid_name(name),"plan":asdict(replace(unlinked(plan),account=""))})


def read_profile(path):
    if path.stat().st_size>16384:
        raise ValueError("单份配置文件不能超过 16 KiB")
    raw=json.loads(path.read_text("utf-8-sig"))
    if not isinstance(raw,dict) or set(raw)!={"format","name","plan"} or raw["format"]!="NTE-Assistant/profile/1":
        raise ValueError("请选择助手导出的单份每日配置")
    if not isinstance(raw["plan"],dict) or not set((*STEPS,"reserve","timeout")) <= set(raw["plan"]) <= set(asdict(Plan())):
        raise ValueError("配置字段不完整或含有不支持的字段")
    return valid_name(raw["name"]),replace(unlinked(Plan(**raw["plan"])),account="")

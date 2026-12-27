"""Searchable local actions. Resolve the current profile or tree again at launch."""
from dataclasses import dataclass
from plans import Plan,DEFAULTS,IncomeOnly
from tasktree import expand
from scheduling import compile_order,Rules
import daily


@dataclass(frozen=True)
class Action:
    key: str
    category: str
    title: str
    detail: str
    button: str
    aliases: str=""


def catalog(db):
    navigation=db.quick_rules.get("travel",Rules()).apply(db.plan)
    wait=db.quick_rules.get("activity",Rules()).timeout or DEFAULTS["仅检查活跃度"].timeout
    result=[
        Action("inspect","内置","画面识别","读取当前游戏画面，不发送按键或点击","识别预览","检测 预览 窗口"),
        Action("activity","内置","每日活跃度",f"只检查活跃度与奖励，不前往副本 · 等待 {wait} 秒","立即检查","日常 F1 签到"),
        Action("travel","内置","硬币记导航",f"传送至魔术舞台后停止 · 至少 {navigation.reserve+40} 点像素 · {navigation.timeout} 秒","仅导航","副本 胡迪尼 传送 本性像素"),
        Action("coffee","内置","咖啡店","检查店长特供关卡和活力，不开始营业","预览 15 秒","3-10 coffee 锤子"),
        Action("income","内置","一咖舍收益","从大世界按 F5 进入店铺，提取收益并返回，不补货","提取收益","店铺 都市大亨")]
    for name,plan in db.plans.items():
        detail=f"{len(plan.enabled())} 个阶段 · 等待 {plan.timeout} 秒"
        if plan.travel or plan.enter:
            detail+=f" · 预留 {plan.reserve} 点"
        result.append(Action("profile:"+name,"每日配置",name,detail,"执行","日常 一条龙"))
    for name,nodes in db.trees.items():
        if nodes:
            result.append(Action("tree:"+name,"任务计划",name,f"{len(nodes)} 个顶层项目 · 按今天的执行条件展开","执行","清单 分组"))
    for key,title in daily.GROUPS.items():
        if (daily.ROOT/(key+".json")).is_file():
            result.append(Action("record:"+key,"录制",title,"本地录制回放 · 可能消耗游戏资源","回放","脚本"))
    return {item.key:item for item in result}


def results(db,items,query="",category="全部"):
    words=query.casefold().split()
    order=dict.fromkeys([*db.pinned,*db.recent,*items])
    for key in order:
        item=items.get(key)
        if not item:
            continue
        if category=="固定与最近":
            if key not in db.pinned and key not in db.recent:
                continue
        elif category not in ("全部",item.category):
            continue
        content=" ".join((item.category,item.title,item.detail,item.aliases,item.button)).casefold()
        if all(word in content for word in words):
            yield item


def resolve(db,key):
    if key=="income":
        return False,["builtin"],IncomeOnly(),"一咖舍 · 尝试提取收益并返回大世界，不补货或购买。请保持游戏在前台。"
    if key=="inspect":
        return True,["builtin"],Plan(),""
    if key=="coffee":
        return True,[],None,""
    if key=="activity":
        return False,["builtin"],db.quick_rules.get(key,Rules()).apply(DEFAULTS["仅检查活跃度"]),""
    if key=="travel":
        navigation=db.quick_rules.get(key,Rules()).apply(db.plan)
        return False,["builtin"],Plan(activity=False,enter=False,rewards=False,
            reserve=navigation.reserve,timeout=navigation.timeout),""
    kind,_,name=key.partition(":")
    if kind=="profile":
        plan=db.plans.get(name)
        if not plan or not plan.enabled():
            raise ValueError("配置已删除或没有启用任务")
        records=[]
        text=name
    elif kind=="tree":
        items=expand(db.trees,name,rules=db.rules)
        records,plan=compile_order(items,db.plans)
        text=" → ".join(i.title for i in items[:8])
        if len(items)>8:
            text+=f" … 共 {len(items)} 项"
    elif kind=="record" and name in daily.GROUPS:
        records,plan,text=[name],None,daily.GROUPS[name]
    else:
        raise ValueError("找不到该任务")
    for group in set(records):
        daily.load(group)
    if records:
        text+="\n录制回放可能消耗资源，不检查本性像素余额。"
    if plan:
        text+=f"\n预留 {plan.reserve} 点 · 等待 {plan.timeout} 秒"
        if plan.wait_summary:
            text+="\n高级设置 · "+plan.wait_summary
        if plan.combat and plan.enter and plan.rewards:
            text+="\n战斗策略 · "+plan.combat_summary
        if plan.auto_payout:
            text+="\n将消耗本性像素 · "+plan.payout_summary
        options=[title for attr,title in (("income","一咖舍收益"),("mission_points","任务积分"),("claim_activity","活跃奖励"),("approach","靠近舞台"),
                 ("combat","辅助战斗"),("souvenir","靠近魔术帽")) if getattr(plan,attr)]
        if options:
            text+="\n实验选项  "+"、".join(options)
    return False,records or ["builtin"],plan,text

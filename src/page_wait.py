"""Per-transition observation windows. Never restart a route or replay a task."""
from plans import STEPS

STAGE_NAMES=("每日活跃度","硬币记导航","进入副本","战斗与领奖")
# Only idempotent guide tabs. Never include F1, travel, payment or confirmation.
TABS={0:((113,350),),1:((113,649),(340,172))}


class PageWait:
    def __init__(self,plan,clock,log,stage=None,*,seconds=None):
        self.plan=plan
        self.clock=clock
        self.log=log
        first=next((STEPS.index(key) for key in plan.order if getattr(plan,key)),0)
        self.reset(first if stage is None else stage,seconds=seconds)

    def reset(self,stage,*,seconds=None,source=None,action=None):
        self.stage=stage
        self.seconds=seconds if seconds is not None else self.plan.wait_seconds(stage)
        self.deadline=self.clock()+self.seconds
        self.retry=0
        self.sent=0
        self.fresh=False
        self.source=source
        self.tab=None
        if action in TABS.get(stage,()) and self.plan.reselect_tabs[stage]:
            self.tab=action

    def active(self):
        now=self.clock()
        self.fresh=False
        if now<self.deadline:
            return True
        limit=self.plan.stage_retries[self.stage]
        if self.retry>=limit:
            return False
        self.retry+=1
        self.fresh=True
        self.deadline=now+self.seconds
        self.log(f"{STAGE_NAMES[self.stage]} · 识别超时，重新核对 {self.retry}/{limit} · {self.seconds} 秒")
        return True

    def observe(self,obs,stable):
        # Any intervening observation cancels the option to reselect this tab.
        if obs!=self.source:
            self.tab=None
        if not self.tab or not self.retry or not stable or self.sent==self.retry:
            return None
        self.sent=self.retry
        self.log("连续确认仍在原页，重选指南标签")
        return self.tab

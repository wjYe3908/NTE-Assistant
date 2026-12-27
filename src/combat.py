"""One short input per validated combat observation. No background input loop."""
from dataclasses import dataclass,field

ZHENHONG_WALK_SECONDS=3
ZHENHONG_WALK=f"W{ZHENHONG_WALK_SECONDS}"


@dataclass(frozen=True)
class CombatScript:
    """Per-team inputs only. Navigation, window access and payment stay outside."""
    rotation_keys: tuple
    walk: int
    duration: int
    attack_limit: int
    e_interval: float
    q_interval: float

    @classmethod
    def from_plan(cls, plan):
        return cls(tuple(plan.rotation_keys), plan.walk, plan.duration,
                   plan.attack_limit, plan.e_interval, plan.q_interval)



@dataclass
class Rotation:
    plan: CombatScript
    walked: int=0
    count: int=0
    last: dict=field(default_factory=dict)

    def next_action(self,elapsed):
        if elapsed>=self.plan.duration or self.count>=self.plan.attack_limit:
            return None
        if self.walked<self.plan.walk:
            self.walked+=1
            return "W"
        keys=self.plan.rotation_keys
        key=keys[self.count%len(keys)]
        self.count+=1
        if key in ("E","Q"):
            interval=self.plan.e_interval if key=="E" else self.plan.q_interval
            if key in self.last and elapsed-self.last[key]<interval:
                return "普攻"
            self.last[key]=elapsed
        return key


def simulate(plan,step=.6):
    from plans import ZHENHONG
    if plan.rotation==ZHENHONG:
        return [(0,ZHENHONG_WALK)]+[(round(ZHENHONG_WALK_SECONDS+i*step,3),"普攻" if i else "E")
                          for i in range(plan.attack_limit) if ZHENHONG_WALK_SECONDS+i*step<plan.duration]
    rotation=Rotation(CombatScript.from_plan(plan))
    result=[]
    for index in range(plan.walk+plan.attack_limit):
        elapsed=round(index*step,3)
        key=rotation.next_action(elapsed)
        if not key:
            break
        result.append((elapsed,key))
    return result

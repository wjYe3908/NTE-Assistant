from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
"""离线验证。此文件不导入 Windows 输入模块。"""
from pathlib import Path
from collections import Counter
import cv2
from coffee import CoffeeTask,Vision

def replay():
    v=cv2.VideoCapture(str(next((Path(__file__).parent/"media").glob("*.mp4"))))
    fps=v.get(cv2.CAP_PROP_FPS)
    vision=Vision()
    task=CoffeeTask(1,0,48,print)
    clicks=Counter()
    hits=[]
    for i in range(int(v.get(cv2.CAP_PROP_FRAME_COUNT))):
        assert v.grab()
        if i%6:
            continue
        ok,img=v.retrieve()
        assert ok
        obs=vision.scene(img)
        action=task.step(obs,i/fps)
        if obs[0]=="营业":
            if action:
                assert obs[1][0]==action and 65<=action[0]<=169 and 550<=action[1]<=660
                hits.append(i/fps)
            continue
        if action:
            if not clicks[action]:
                print(f"{i/fps:.1f}s",action)
            clicks[action]+=1
        if task.done:
            break
    v.release()
    print(clicks)
    assert task.done and task.count==1 and task.spent==48
    assert clicks["F"]==clicks[2290,1340]==clicks[1546,1136]==1
    print(f"锤子点击 {len(hits)} 次，首末时间 {hits[0]}–{hits[-1]} 秒")
    assert len(hits)>=23 and min(hits)>=13 and max(hits)>60

def guards():
    # 中途启动时不点击开始营业或领取，遇到连续订单则检查连击变化。
    def order(bits):
        return ("营业",((117,605),bits))
    task=CoffeeTask(1,0,48,lambda m:None)
    assert task.step(order(0),0) is None
    assert task.step(order(0),.2)==(117,605)
    assert task.step(order(0),.3) is None
    assert task.step(order(65535),5)==(117,605)
    assert task.step(order(65535),8)==(117,605)
    assert task.step(("营业",None),9) is None
    for i in range(10,14):
        assert task.step(("结算",(48,574)),i) is None
    assert task.done and task.spent==0
    task=CoffeeTask(1,0,48,lambda m:None)
    for i in range(10):
        task.step(order(123),i)
    assert task.done and task.spent==0
    for reserve,limit,expected in [(575,48,0),(0,47,0),(574,48,1)]:
        task=CoffeeTask(2,reserve,limit,lambda m:None)
        seq=[("关卡",622)]*2+[("营业",None)]+[("未知",None)]*2+[("结算",(48,622))]*6+[("关卡",573)]*3
        actions=[task.step(o,i) for i,o in enumerate(seq)]
        assert actions.count((1546,1136))==expected and task.done and task.count==0
        assert actions.count((2290,1340))==1
    task=CoffeeTask(1,0,48,print)
    assert task.step(("未知",None),13) is None and task.done

if __name__=="__main__":
    guards()
    replay()


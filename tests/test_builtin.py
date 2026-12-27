import sys
from pathlib import Path
import unittest
import cv2 as cv
import numpy as np
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from builtin import Guide,run_route,MILESTONES
from plans import Plan


class GuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.guide=Guide()

    def sample(self):
        frame=np.zeros((1152,2048),np.uint8)
        for name,(x,y,tile) in self.guide.tiles.items():
            if name not in ("guide","pixel","close","guideTab","exp","coin","go"):
                continue
            h,w=tile.shape
            frame[y:y+h,x:x+w]=tile
        cv.putText(frame,"3/360",(1710,69),cv.FONT_HERSHEY_SIMPLEX,1,255,2)
        return cv.cvtColor(frame,cv.COLOR_GRAY2BGR)

    def test_world_notification_badges(self):
        frame=np.zeros((1152,2048),np.uint8)
        for name in ("hud4","bag","f1","hud3"):
            x,y,tile=self.guide.tiles[name]
            h,w=tile.shape
            frame[y:y+h,x:x+w]=tile
        def detect():
            return self.guide.detect(cv.resize(cv.cvtColor(frame,cv.COLOR_GRAY2BGR),(2560,1440)))[0]
        self.assertEqual(detect(),"游戏主界面")
        frame[y:y+h,x:x+w]=0
        self.assertEqual(detect(),"未知")

    def test_activity_only_stops_before_materials(self):
        for page in ("活跃奖励已领完","硬币记入口","魔术舞台交互","异象界域·硬币记 VI"):
            with patch("builtin.Guide") as mock:
                mock.return_value.detect.return_value=(page,"100/360")
                run_route(lambda:None,self.fail,lambda s:None,False,iter(range(100)).__next__,activity_only=True)

    def test_offset_bonus_requires_zero_and_red_stairs(self):
        g=self.guide
        frame=np.zeros((1152,2048,3),np.uint8)
        for name in ("arenaExit","arenaHud","arenaBonus","arenaZero"):
            x,y,t=g.tiles[name]
            if name=="arenaBonus":
                x-=34
                y+=3
            h,w=t.shape
            frame[y:y+h,x:x+w]=t[:,:,None]
        self.assertEqual(g.detect(frame)[0],"副本战斗")
        for left in (740,1190):
            frame[540:720,left:left+120]=(26,24,120)
        self.assertEqual(g.detect(frame),("副本起点","0/4"))
        frame[y:y+h,x:x+w]=0
        self.assertEqual(g.detect(frame)[0],"副本战斗")

    def test_prompt_when_f1_obscured(self):
        g=self.guide
        frame=np.zeros((1152,2048),np.uint8)
        for name in ("bag","hud3","stageKey","stageLabel"):
            x,y,t=g.tiles[name]
            h,w=t.shape
            frame[y:y+h,x:x+w]=t
        frame=cv.cvtColor(frame,cv.COLOR_GRAY2BGR)
        for title,expected in (("胡迪尼的魔术舞台","魔术舞台交互"),("领取纪念品","未知")):
            with patch.object(g,"rec",return_value=([(title,.85)]*2,None)):
                self.assertEqual(g.detect(frame)[0],expected)
        with patch.object(g,"rec",return_value=([("胡迪尼的魔术舞台",.85),("未知",.8)],None)):
            self.assertEqual(g.detect(frame)[0],"未知")

    def test_night_stage_drift(self):
        g=self.guide
        frame=np.zeros((1152,2048,3),np.uint8)
        frame[306:507,880:920]=frame[306:507,1140:1180]=(29,45,195)
        tile=g.tiles["curtain"][2]
        for scale in (1,1.16):
            sample=cv.resize(tile,None,fx=scale,fy=scale)
            h,w=sample.shape
            g.frame=frame.copy()
            g.gray=np.zeros(frame.shape[:2],np.uint8)
            g.gray[155:155+h,879:879+w]=sample
            self.assertTrue(g.stage_front())
            g.frame[306:507,880:920]=0
            self.assertFalse(g.stage_front())

    def test_stage_reporting(self):
        reports=[]
        with patch("builtin.Guide") as mock:
            mock.return_value.detect.side_effect=[("未知",None),("硬币记入口","60/360"),
                                                   ("硬币记入口","60/360"),("本性像素不足",None)]
            run_route(lambda:None,lambda _:None,lambda _:None,False,
                      progress=lambda *args:reports.append(args))
        self.assertEqual(reports,[(1,"硬币记入口"),(2,"本性像素不足")])

    def test_match(self):
        for w in (1280,1920,2560):
            frame=cv.resize(self.sample(),(w,w*9//16))
            self.assertEqual(self.guide.detect(frame)[0],"硬币记入口")

    def test_reject(self):
        f=self.sample()
        f[630:700,860:990]=0
        self.assertNotEqual(self.guide.detect(f)[0],"硬币记入口")

    def test_score_recognition(self):
        for n in (20,40,60,80,100,0,65):
            frame=np.zeros((1152,2048,3),np.uint8)
            cv.putText(frame,str(n),(400,275),cv.FONT_HERSHEY_DUPLEX,2,(255,255,255),4)
            self.guide.frame=frame
            self.assertEqual(self.guide.activity_score(),str(n) if n in (0,20,40,60,80) else None,n)

    def test_partial_gates(self):
        from dataclasses import replace
        plan=Plan(souvenir=True,payout="普通 40",leave=True,defer_activity=True)
        for k in ("defer_activity","activity","travel","leave","enter","rewards","souvenir"):
            self.assertFalse(replace(plan,**{k:False}).can_defer)
        for detail in ("已确认 0/5 档对勾","活跃度 20/100 · 已确认 2/5 档对勾","活跃度 100/100 · 已确认 1/5 档对勾","活跃度 40/100 · 已确认 1/5 档对勾"):
            with patch("builtin.Guide") as mock:
                mock.return_value.detect.return_value=("每日活跃度",detail)
                run_route(lambda:None,self.fail,lambda _:None,True,plan=plan)
                run_route(lambda:None,self.fail,lambda _:None,False,plan=Plan())
                if "40/100" not in detail:
                    run_route(lambda:None,self.fail,lambda _:None,False,plan=plan)

    def test_terminal_recheck(self):
        from builtin import recheck_activity
        from unittest.mock import Mock
        for page,expected in [(("每日活跃度","活跃度 80/100 · 已确认 2/5 档对勾"),[]),
                              (("异象界域·硬币记 VI","320/360"),[]),
                              (("活跃奖励候选",(1755,258)),[(1755,258)])]:
            actions=[]
            g=Mock()
            g.detect.return_value=page
            result=recheck_activity(g,lambda:None,actions.append,lambda _:None,iter(range(100)).__next__,Plan(claim_activity=True),None,None)
            self.assertEqual(actions,expected)
            self.assertEqual(result,"待接管")

    def test_activity_requires_all_five(self):
        frame=np.zeros((1152,2048,3),np.uint8)
        for name in ("guide","close","activityTab","activityIcon","fullScore"):
            x,y,t=self.guide.tiles[name]
            h,w=t.shape
            frame[y:y+h,x:x+w]=t[:,:,None]
        tick=self.guide.tiles["claimed"][2]
        pink=np.array([151,65,251],dtype=float)
        for x in (729,987,1241,1496,1755):
            self.assertEqual(self.guide.detect(frame)[0],"每日活跃度")
            frame[235:283,x-24:x+24]=np.clip(tick[:,:,None]*pink/130,0,255)
        self.assertEqual(self.guide.detect(frame)[0],"活跃奖励已领完")

    def test_activity_candidates(self):
        frame=np.zeros((1152,2048,3),np.uint8)
        for name in ("guide","close","activityTab","activityIcon","fullScore"):
            x,y,t=self.guide.tiles[name]
            h,w=t.shape
            frame[y:y+h,x:x+w]=t[:,:,None]
        for cx in MILESTONES:
            cv.rectangle(frame,(cx-10,248),(cx+10,268),(255,255,255),-1)
        for width in (1280,1920,2048,2560):
            self.assertEqual(self.guide.detect(cv.resize(frame,(width,width*9//16))),("活跃奖励候选",(1755,258)))
        no_score=frame.copy()
        no_score[y:y+h,x:x+w]=0
        self.assertEqual(self.guide.detect(no_score)[0],"每日活跃度")
        frame[230:286,701:757]=255
        self.assertEqual(self.guide.detect(frame)[0],"每日活跃度")

    def test_activity_opt_in_guard(self):
        target=("活跃奖励候选",(1755,258))
        complete=("活跃奖励已领完","100/100")
        for enabled,preview,expected in [(False,False,[]),(True,True,[]),(True,False,[(1755,258)])]:
            actions=[]
            with patch("builtin.Guide") as mock:
                mock.return_value.detect.side_effect=[target]*5+[complete]*2
                run_route(lambda:None,actions.append,lambda s:None,preview,iter(range(80)).__next__,
                          plan=Plan(travel=False,claim_activity=enabled))
            self.assertEqual(actions,expected)
        with patch("builtin.Guide") as mock:
            actions=[]
            mock.return_value.detect.side_effect=[target]*2+[("游戏主界面",None)]*30
            result=run_route(lambda:None,actions.append,lambda s:None,False,iter(range(80)).__next__,
                             plan=Plan(claim_activity=True))
            self.assertEqual(result,"待接管")
            self.assertEqual(actions,[(1755,258)])

    def test_map_requires_verified_origin_and_cost(self):
        for balance,cost,expected in [(None,"40",[]),("6/360","40",[]),
                ("40/360","80",[(1875,665)]),("40/360","40",[(1875,665),(1755,1025)])]:
            steps=([("硬币记入口",balance)]*2 if balance else [])
            steps+=[("胡迪尼的魔术舞台",cost)]*4+[("游戏主界面",None)]*2
            actions=[]
            with patch("builtin.Guide") as mock:
                mock.return_value.detect.side_effect=steps
                run_route(lambda:None,actions.append,lambda s:None,False,iter(range(100)).__next__)
            self.assertEqual(actions,expected)

    def test_stage_interaction_and_selection(self):
        for balance,expected in [(None,["F"]),("7/360",["F"]),("40/360",["F",(170,451),(1640,1044)])]:
            actions=[]
            with patch("builtin.Guide") as mock:
                mock.return_value.detect.side_effect=([("魔术舞台交互",None)]*4+
                    [("异象界域·合订本",balance)]*4+[("异象界域·硬币记 VI",balance)]*4+
                    [("副本起点","0/4")]*2)
                run_route(lambda:None,actions.append,lambda s:None,False,iter(range(100)).__next__)
            self.assertEqual(actions,expected)

    def test_arena_start(self):
        frame=np.zeros((1152,2048,3),np.uint8)
        for name in ("arenaExit","arenaHud","arenaBonus","arenaZero"):
            x,y,t=self.guide.tiles[name]
            h,w=t.shape
            frame[y:y+h,x:x+w]=t[:,:,None]
        for w in (1280,1920,2048,2560):
            self.assertEqual(self.guide.detect(cv.resize(frame,(w,w*9//16))),("副本起点","0/4"))
        frame[y:y+h,x:x+w]=0
        self.assertEqual(self.guide.detect(frame)[0],"副本战斗")

    def test_success_marker_moves_and_never_claims(self):
        frame=np.zeros((1152,2048,3),np.uint8)
        for name in ("arenaExit","success"):
            x,y,t=self.guide.tiles[name]
            h,w=t.shape
            frame[y:y+h,x:x+w]=t[:,:,None]
        self.assertEqual(self.guide.detect(frame),("挑战成功",None))
        marker=self.guide.tiles["rewardMarker"][2]
        h,w=marker.shape
        for x,direction in [(600,"左前方"),(1061,"正前方"),(1380,"右前方")]:
            f=frame.copy()
            f[415:415+h,x:x+w]=marker[:,:,None]
            self.assertTrue(self.guide.detect(f)[1].startswith(direction))
            run_route(lambda:f,self.fail,lambda s:None,False,iter(range(100)).__next__)

    def test_souvenir_prompt_takes_priority(self):
        frame=np.zeros((1152,2048,3),np.uint8)
        for name in ("arenaExit","success","stageKey","gift"):
            self.assertNotEqual(self.guide.detect(frame)[0],"领取纪念品")
            x,y,t=self.guide.tiles[name]
            h,w=t.shape
            frame[y:y+h,x:x+w]=t[:,:,None]
        self.assertEqual(self.guide.detect(frame)[0],"领取纪念品")
        run_route(lambda:frame,self.fail,lambda s:None,False,iter(range(100)).__next__)

    def test_claim_costs_never_trigger_input(self):
        frame=np.zeros((1152,2048,3),np.uint8)
        for name in ("confirm","consume","normal","twice"):
            x,y,t=self.guide.tiles[name]
            h,w=t.shape
            frame[y:y+h,x:x+w]=t[:,:,None]
        self.assertEqual(self.guide.detect(frame)[1],"未核实领取费用")
        for name in ("singleCost","doubleCost"):
            x,y,t=self.guide.tiles[name]
            h,w=t.shape
            frame[y:y+h,x:x+w,2]=cv.normalize(t,None,0,255,cv.NORM_MINMAX)
        self.assertIn("均标红",self.guide.detect(frame)[1])
        run_route(lambda:frame,self.fail,lambda s:None,False,iter(range(100)).__next__)

    def test_exit_requires_domain_text_and_never_confirms(self):
        frame=np.zeros((1152,2048,3),np.uint8)
        for name in ("exitTitle","exitSpace"):
            self.assertNotEqual(self.guide.detect(frame)[0],"异象空间退出确认")
            x,y,t=self.guide.tiles[name]
            h,w=t.shape
            frame[y:y+h,x:x+w]=t[:,:,None]
        self.assertEqual(self.guide.detect(frame)[0],"异象空间退出确认")
        for preview in (False,True):
            logs=[]
            run_route(lambda:frame,self.fail,logs.append,preview,iter(range(100)).__next__)
            self.assertIn("退出确认",logs[-1])

    def test_return_to_world_cannot_restart(self):
        with patch("builtin.Guide") as mock:
            mock.return_value.detect.side_effect=[(p,None) for p in (
                "异象空间退出确认","游戏主界面","未知","游戏主界面","游戏主界面")]
            logs=[]
            run_route(lambda:None,self.fail,logs.append,False,iter(range(100)).__next__)
            self.assertEqual(mock.return_value.detect.call_count,5)
            self.assertIn("已回到大世界",logs[-1])

    def test_selected_coin_low_balance(self):
        logs=[]
        with patch("builtin.Guide") as mock:
            mock.return_value.detect.return_value=("异象界域·硬币记 VI","7/360")
            run_route(lambda:None,self.fail,logs.append,False,iter(range(100)).__next__)
        self.assertIn("不足 40",logs[-1])

    def test_low_popup_requires_pixel_message(self):
        frame=np.zeros((1152,2048,3),np.uint8)
        for name in ("lowTitle","lowPixel"):
            self.assertNotEqual(self.guide.detect(frame)[0],"本性像素不足")
            x,y,t=self.guide.tiles[name]
            h,w=t.shape
            frame[y:y+h,x:x+w]=t[:,:,None]
        for w in (1280,1920,2048,2560):
            self.assertEqual(self.guide.detect(cv.resize(frame,(w,w*9//16)))[0],"本性像素不足")
        run_route(lambda:frame,self.fail,lambda s:None,False)

    def test_insufficient_popup_interrupts_selection(self):
        actions=[]
        logs=[]
        with patch("builtin.Guide") as mock:
            mock.return_value.detect.side_effect=[("异象界域·合订本","40/360")]*2+[("本性像素不足",None)]
            run_route(lambda:None,actions.append,logs.append,False,iter(range(100)).__next__)
        self.assertEqual(actions,[(170,451)])
        self.assertIn("不补充",logs[-1])

    def test_duplicate_and_preview(self):
        for preview,value,expected in [(True,"40/360",[]),(False,None,[]),(False,"3/360",[]),(False,"40/360",[(1875,665)])]:
            actions=[]
            with patch("builtin.Guide") as mock:
                mock.return_value.detect.return_value=("硬币记入口",value)
                run_route(lambda:None,actions.append,lambda s:None,preview,iter(range(100)).__next__)
            self.assertEqual(actions,expected)

if __name__=="__main__":
    unittest.main()

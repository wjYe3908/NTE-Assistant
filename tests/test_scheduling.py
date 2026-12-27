import sys, unittest, tempfile
from pathlib import Path
from datetime import datetime,timedelta
from dataclasses import replace
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from scheduling import Timer,Timetable,Item,Sequence,compile_order
from plans import Preferences,Plan

class Jobs(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.folder=Path(d.name)
        self.db=Timetable(self.folder)
        self.now=datetime(2026,12,28,7,30)
        self.item=Timer("每日一条龙",7,30,"01234")
        self.run=Mock(return_value="已启动")

    def test_no_duplicate_after_restart(self):
        self.db.store(self.item)
        self.assertFalse(self.db.poll(self.now-timedelta(minutes=1),self.run))
        self.db.poll(self.now,self.run)
        self.assertEqual(Timetable(self.folder).poll(self.now,self.run),[])
        self.run.assert_called_once_with("每日一条龙",True)

    def test_conflict_and_busy(self):
        self.db.store(self.item)
        self.db.store(replace(self.item,preview=False))
        self.run.return_value="跳过 · 正在运行"
        events=self.db.poll(self.now,self.run)
        self.assertEqual(len(events),2)
        self.assertIn("同一分钟",events[-1][-1])
        self.assertFalse(self.db.poll(self.now+timedelta(minutes=1),self.run))
        self.run.assert_called_once()

    def test_disabled_edit_rename_delete(self):
        ident=self.db.store(replace(self.item,enabled=False))
        self.assertEqual(self.db.poll(self.now,self.run),[])
        self.db.store(replace(self.item,preview=False),ident)
        self.db.rename(self.item.profile,"测试")
        self.db.poll(self.now,self.run)
        self.run.assert_called_once_with("测试",False)
        self.db.delete(ident)
        self.assertEqual(self.db.entries(),[])

    def test_week_and_midnight(self):
        saturday=self.now+timedelta(days=5)
        self.db.store(self.item)
        self.assertEqual(self.db.poll(saturday,self.run),[])
        self.assertEqual(self.item.next_time(saturday),self.now+timedelta(days=7))
        self.assertEqual(replace(self.item,days="1",hour=0,minute=0).next_time(self.now),datetime(2026,12,29))
        for change in (dict(days=""),dict(hour=24),dict(minute=60),dict(days="9")):
            with self.assertRaises(ValueError):
                replace(self.item,**change)

    def test_failure_does_not_replay(self):
        self.db.store(self.item)
        self.run.side_effect=RuntimeError("不可用")
        self.assertIn("启动失败",self.db.poll(self.now,self.run)[0][1])
        self.db.poll(self.now,self.run)
        self.run.assert_called_once()

    def test_legacy(self):
        with tempfile.TemporaryDirectory() as folder:
            import sqlite3
            path=Path(folder)
            db=sqlite3.connect(path/"timers.sqlite")
            db.execute("CREATE TABLE timer(id INTEGER PRIMARY KEY,profile TEXT,hour INTEGER,minute INTEGER,days TEXT,preview INTEGER,enabled INTEGER,last TEXT,result TEXT)")
            db.execute("INSERT INTO timer VALUES(1,'每日一条龙',7,30,'01234',1,1,'','')")
            db.commit()
            db.close()
            self.assertEqual(Timetable(path).entries(),[(1,self.item,"","")])
            self.assertEqual(Timetable(path).entries()[0][1].grace,0)

    def test_once(self):
        single=replace(self.item,once="2027-01-02",kind="tree")
        self.assertEqual(single.next_time(self.now),datetime(2027,1,2,7,30))
        self.db.store(single)
        self.assertFalse(self.db.poll(self.now,self.run))
        self.db.poll(datetime(2027,1,2,7,30),self.run)
        self.run.assert_called_once_with(single.profile,True,"tree")
        self.assertFalse(self.db.entries()[0][1].enabled)
        self.assertFalse(self.db.poll(datetime(2027,1,9,7,30),self.run))

    def test_skip_once(self):
        paused=replace(self.item,days="0",skip="2026-12-28")
        self.assertEqual(paused.next_time(self.now-timedelta(days=7)),self.now+timedelta(days=7))
        self.db.store(paused)
        self.assertFalse(self.db.poll(self.now,self.run))
        self.db.poll(self.now+timedelta(days=7),self.run)
        self.run.assert_called_once()

    def test_catchup(self):
        before=self.now-timedelta(minutes=3)
        self.db.store(replace(self.item,grace=5),now=before)
        late=self.now+timedelta(minutes=5)
        self.assertFalse(self.db.poll(late,self.run))
        self.assertFalse(self.db.poll(late+timedelta(minutes=1),self.run,before))
        self.assertIn("补跑",self.db.poll(late,self.run,before)[0][1])
        self.assertFalse(Timetable(self.folder).poll(late,self.run,before))
        self.run.assert_called_once()

    def test_priority_and_names(self):
        before=self.now-timedelta(minutes=2)
        self.db.store(replace(self.item,kind="tree",grace=15),now=before)
        self.db.store(replace(self.item,minute=35),now=before)
        self.db.rename(self.item.profile,"改名","tree")
        result=self.db.poll(self.now+timedelta(minutes=5),self.run,before)
        self.assertEqual(result[1][0],"改名")
        self.assertIn("同一分钟",result[1][1])
        self.run.assert_called_once_with(self.item.profile,True)

    def test_upcoming(self):
        self.db.store(replace(self.item,skip="2026-12-29"))
        self.db.store(replace(self.item,once="2026-12-30"))
        self.db.store(replace(self.item,enabled=False))
        rows=list(self.db.upcoming(self.now))
        self.assertEqual(len(rows),4)
        self.assertEqual([r[-1] for r in rows],[False,True,False,False])

    def test_invalid_time_options(self):
        for changes in (dict(grace=7),dict(kind="unknown"),dict(once="2027-02-29"),dict(skip="2026-01-35")):
            self.assertRaises(ValueError,replace,self.item,**changes)

    def test_queue(self):
        prefs=Preferences(self.folder)
        seq=Sequence()
        seq.change("insert",-1,Item("profile",prefs.current))
        seq.change("insert",0,Item("record","entry"))
        with self.assertRaises(ValueError):
            compile_order(seq.items,prefs.plans)
        seq.change("up",1)
        self.assertEqual(compile_order(seq.items,prefs.plans),(["entry"],prefs.plan))
        seq.change("copy",0)
        self.assertEqual(compile_order(seq.items,prefs.plans)[0],["entry","entry"])
        seq.change("undo",1)
        self.assertEqual(compile_order(seq.items,prefs.plans,1),([],prefs.plan))
        seq.change("toggle",0)
        self.assertEqual(compile_order(seq.items,prefs.plans),([],prefs.plan))
        prefs.sequence=seq.items
        prefs.edit("重命名","白天")
        prefs.save()
        loaded=Preferences(self.folder)
        self.assertEqual(loaded.sequence[1].name,"白天")
        with self.assertRaises(ValueError):
            loaded.edit("删除")

if __name__=="__main__":
    unittest.main()

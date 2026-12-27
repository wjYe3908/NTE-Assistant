import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from plans import Preferences
from tasktree import Editor
from scheduling import Item,Rules
from quickrun import catalog,results,resolve


class QuickTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)
        self.db=Preferences(self.path)
        local=patch("daily.ROOT",self.path)
        local.start()
        self.addCleanup(local.stop)

    def test_search_order(self):
        db=self.db
        db.pinned=["travel","outdated"]
        db.recent=["travel","coffee"]
        items=catalog(db)
        self.assertEqual([a.key for a in results(db,items,category="固定与最近")],["travel","coffee"])
        self.assertEqual([a.key for a in results(db,items,"COFFEE 关卡")],["coffee"])
        self.assertFalse(list(results(db,items,"硬币记","录制")))
        self.assertTrue(resolve(db,"coffee")[0])
        self.assertTrue(resolve(db,"inspect")[0])

    def test_names(self):
        db=self.db
        db.pinned=["profile:"+db.current]
        db.edit("重命名","工作日")
        self.assertEqual(db.pinned,["profile:工作日"])
        db.edit("删除")
        self.assertEqual(db.pinned,[])
        e=Editor(db)
        db.recent=["tree:"+e.name]
        e.manage("重命名","周六")
        self.assertEqual(db.recent,["tree:周六"])

    def test_settings(self):
        db=self.db
        db.change(combat=True,claim_activity=True,reserve=90)
        db.quick_rules["travel"]=Rules(60,23)
        db.save()
        restored=Preferences(self.path)
        nav=resolve(restored,"travel")[2]
        self.assertEqual((nav.threshold,nav.timeout,nav.enabled()),(130,23,["travel"]))
        self.assertFalse(nav.combat)
        self.assertFalse(resolve(restored,"activity")[2].claim_activity)
        db.quick_rules["travel"]=Rules(120,45)
        self.assertEqual(resolve(db,"travel")[2].threshold,160)
        self.assertEqual(db.plan.reserve,90)

    def test_tree(self):
        db=self.db
        db.sequence=[Item("profile",db.current)]
        key="tree:"+db.active_tree
        db.rules[db.active_tree]=Rules(100,22)
        self.assertEqual(resolve(db,key)[2].reserve,100)
        self.assertEqual(db.plan.reserve,0)
        db.sequence=[Item("record","entry")]
        self.assertRaises(ValueError,resolve,db,key)
        (self.path/"entry.json").write_text("[]")
        self.assertIn("record:entry",catalog(db))
        self.assertRaises(ValueError,resolve,db,"record:entry")
        self.assertRaises(ValueError,resolve,db,"record:../entry")

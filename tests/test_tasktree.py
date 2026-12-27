from pathlib import Path
import json,sys,tempfile,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from plans import Preferences
from scheduling import Item,Rules
from datetime import date
from tasktree import Editor,expand

a=Item("record","entry")
b=Item("record","reward")
g=Item("group","登录",children=(a,b),repeat=2)


class TreeTests(unittest.TestCase):
    def setUp(self):
        directory=tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder=Path(directory.name)
        self.db=Preferences(self.folder)
        self.editor=Editor(self.db)

    def test_upgrade(self):
        self.db.save()
        data=json.loads(self.db.path.read_text("utf8"))
        del data["trees"],data["active_tree"]
        data["sequence"]=[dict(kind="record",name="entry",enabled=False)]
        self.db.path.write_text(json.dumps(data),"utf8")
        old=Preferences(self.folder)
        self.assertFalse(old.sequence[0].enabled)
        old.save()
        self.assertEqual(Preferences(self.folder).trees,old.trees)

    def test_group_toggle_keeps_children(self):
        self.db.sequence=[g,a]
        self.editor.change("启停",(0,0))
        self.editor.change("启停",(0,))
        self.assertEqual(self.editor.compile()[0],["entry"])
        self.editor.change("启停",(0,))
        self.assertEqual(self.editor.compile()[0],["reward","reward","entry"])
        self.assertRaises(ValueError,self.editor.compile,(0,0))

    def test_start_inside_group(self):
        self.db.sequence=[a,g,b]
        self.assertEqual(self.editor.compile((1,1))[0],["reward","entry","reward","reward"])

    def test_move(self):
        self.db.sequence=[a,g,Item("group","第二组")]
        self.assertEqual(self.editor.move((0,),(2,)),(1,0))
        self.assertEqual(self.editor.move((0,1),(1,)),(1,1))
        self.assertEqual(self.db.sequence[1].children,(a,b))
        self.assertRaises(ValueError,self.editor.move,(0,),(0,0))
        self.assertEqual(self.editor.change("移出",(1,0)),(2,))
        self.assertEqual(self.editor.change("撤销"),(1,0))
        self.assertEqual(self.db.sequence[1].children,(a,b))

    def test_links_and_rename(self):
        self.db.sequence=[g]
        self.editor.manage("新建","晚间")
        self.editor.change("添加",(),Item("link","默认计划"))
        self.editor.select("默认计划")
        with self.assertRaises(ValueError):
            self.editor.change("添加",(),Item("link","晚间"))
        self.assertEqual(self.db.sequence,[g])
        self.assertRaises(ValueError,self.editor.manage,"删除")
        self.editor.manage("重命名","签到")
        self.editor.select("晚间")
        self.assertEqual(self.db.sequence[0].name,"签到")
        self.assertEqual(self.editor.compile()[0],["entry","reward"]*2)
        self.db.save()
        self.assertEqual(Preferences(self.folder).trees,self.db.trees)

    def test_copy_and_nested_profile(self):
        self.db.sequence=[Item("group","组",children=(Item("profile","每日一条龙"),))]
        self.editor.manage("复制","副本")
        self.editor.change("删除",(0,0))
        self.assertEqual(self.editor.items[0].children,())
        self.db.edit("重命名","工作日")
        self.assertRaises(ValueError,self.db.edit,"删除")
        self.editor.select("默认计划")
        self.assertEqual(self.editor.compile()[1],self.db.plan)

    def test_clipboard_history(self):
        e=self.editor
        e.change("添加",(),g)
        e.change("复制子树",(0,))
        e.manage("新建","另一份")
        e.change("粘贴")
        e.change("删除",(0,1))
        e.select("默认计划")
        self.assertEqual(e.items,[g])
        e.change("撤销")
        self.assertEqual(e.items,[])
        e.select("另一份")
        e.change("撤销")
        self.assertEqual(e.items,[g])
        e.change("重做")
        self.assertEqual(e.items[0].children,(a,))
        e.change("撤销")
        e.change("启停",(0,0))
        e.change("重做")
        self.assertFalse(e.items[0].children[0].enabled)
        e.change("启用全部子任务",(0,))
        self.assertEqual(e.items,[g])

    def test_clipboard_cycle(self):
        e=self.editor
        e.manage("新建","子计划")
        e.select("默认计划")
        e.change("添加",(),Item("link","子计划"))
        e.change("复制子树",(0,))
        e.select("子计划")
        self.assertEqual(e.references(),[("默认计划",(0,))])
        e.manage("重命名","改名")
        self.assertRaises(ValueError,e.change,"粘贴")
        self.assertEqual(e.items,[])

    def test_trace(self):
        trace=[]
        items=expand({"主":[Item("link","子")],"子":[g,Item("record","entry",enabled=False)]},"主",trace=trace)
        self.assertEqual(items,[a,b,a,b])
        self.assertEqual(trace[2],(("主","子","登录 2/2"),a,3))
        self.assertEqual([i for _,_,i in trace],[1,2,3,4,None])

    def test_inheritance(self):
        e=self.editor
        e.set_rules((),Rules(80,44,"01234"))
        child=Item("profile",self.db.current,rules=Rules(10,8))
        self.db.sequence=[Item("group","日常",children=(child,),rules=Rules(20,30,"0"))]
        monday=date(2026,12,21)
        plan=e.compile(day=monday)[1]
        self.assertEqual((plan.reserve,plan.timeout),(80,8))
        self.assertEqual(self.db.plan.reserve,0)
        self.assertRaises(ValueError,e.compile,(0,0),day=date(2026,12,22))
        self.assertRaises(ValueError,e.compile,day=date(2026,12,26))
        self.db.save()
        loaded=Preferences(self.folder)
        self.assertEqual(Editor(loaded).compile(day=monday)[1],plan)
        e.manage("复制","新")
        self.assertEqual(e.rules.reserve,80)
        e.manage("重命名","新一")
        self.assertNotIn("新",self.db.rules)
        e.set_rules((),Rules(100))
        e.change("撤销")
        self.assertEqual(e.rules.reserve,80)
        e.change("重做")
        self.assertEqual(e.rules.reserve,100)

    def test_reference_dates(self):
        e=self.editor
        e.set_rules((),Rules(120,45,"56"))
        self.db.sequence=[Item("profile",self.db.current)]
        e.manage("新建","主")
        self.db.sequence=[a,Item("link","默认计划",rules=Rules(20,10,"05"))]
        trace=[]
        self.assertIsNone(e.compile(trace=trace,day=date(2026,12,21))[1])
        self.assertEqual(trace[-1][2],None)
        sat=e.compile(day=date(2026,12,26))[1]
        self.assertEqual((sat.reserve,sat.timeout),(120,10))
        self.assertIsNone(e.compile(day=date(2026,12,27))[1])

    def test_move_inheritance(self):
        self.db.sequence=[g,Item("group","晚间",rules=Rules(75,22,"56"))]
        calls=[]
        e=self.editor
        e.move((0,0),(1,),confirm=lambda x,y:calls.append((x,y)))
        self.assertIn("重复 2",calls[0][0])
        self.assertIn("75",calls[0][1])
        self.assertEqual(e.items[0],g)
        self.assertEqual(e.history,{})
        e.move((0,0),(1,),confirm=lambda *_:True)
        self.assertEqual(e.items[1].children,(a,))

    def test_rules_input(self):
        for kwargs in (dict(reserve=-1),dict(timeout=91),dict(days=""),dict(days="7"),dict(timeout=True)):
            self.assertRaises(ValueError,Rules,**kwargs)

    def test_guards(self):
        self.db.sequence=[Item("group","批量",children=(g,)*4,repeat=10)]
        self.assertRaises(ValueError,self.editor.compile)
        self.db.sequence=[Item("group","非法顺序",children=(Item("profile","每日一条龙"),b))]
        self.assertRaises(ValueError,self.editor.compile)
        self.assertRaises(ValueError,expand,{"错误":[Item("link","不存在")]},"错误")
        self.assertRaises(ValueError,Item,"record","entry",children=(g,))

if __name__=="__main__":
    unittest.main()

import sys,unittest,tempfile,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import main
import tkinter as tk

def walk(w):
    for child in w.winfo_children():
        if not isinstance(child,tk.Toplevel):
            yield child
            yield from walk(child)

class Dashboard(unittest.TestCase):
    def test_daily_chain_dashboard(self):
        def inspect(root):
            root.update()
            def visible(text):
                return next(w for w in walk(root) if isinstance(w,(tk.Button,tk.Label))
                            and w.winfo_ismapped() and w.cget("text")==text)
            try:
                self.assertTrue(main.Preferences().plan.coin_first)
                labels=["硬币记导航","进入副本","战斗与领奖","每日活跃度","完成后"]
                rows=[visible(title).winfo_rooty() for title in labels]
                self.assertEqual(rows,sorted(rows))
                visible("每日活跃度").event_generate("<Button-1>")
                root.update()
                self.assertTrue(visible("先连战，退出后查活跃度").winfo_ismapped())
                self.assertTrue(visible("每局 40 点 · 不足 40 点退出").winfo_ismapped())
            finally:
                root.destroy()
        with tempfile.TemporaryDirectory() as folder,patch("daily.ROOT",Path(folder)),patch("plans.ROOT",Path(folder)),patch.object(tk.Tk,"mainloop",inspect),patch.object(main,"find_game",side_effect=main.Stopped):
            main.main()

    def test_layout(self):
        def inspect(root):
            root.update()
            widgets=list(walk(root))
            def find(text):
                return next(w for w in walk(root) if isinstance(w,(tk.Button,tk.Label)) and w.cget('text')==text)
            self.assertTrue(find('开始执行').winfo_ismapped())
            self.assertFalse(find('自动运行').winfo_ismapped())
            for size in (root.winfo_geometry().split('+')[0],'%dx%d'%root.minsize()):
                root.geometry(size)
                root.update()
                for page in ['启动','实时触发','独立任务','快速运行','任务计划','定时运行','悬浮小窗','快捷键','通知设置','咖啡店','自定义录制','设置','运行日志','每日任务']:
                    find(page).event_generate('<Button-1>')
                    root.update()
                    visible=[w for w in widgets if w.winfo_ismapped()]
                    print(size,page,[(w.cget("text"),w.winfo_width(),w.winfo_reqwidth()) for w in visible if isinstance(w,(tk.Label,tk.Button)) and w.winfo_width()<w.winfo_reqwidth()-2])
                    self.assertTrue(find('停止  F8').winfo_ismapped())
                    self.assertTrue(any(isinstance(w,tk.Text) and w.winfo_height()>35 for w in visible))
                    self.assertEqual(find('开始执行').winfo_ismapped(),page=='每日任务')
                    self.assertEqual(find('自动运行').winfo_ismapped(),page=='咖啡店')
            menu=find("折叠导航")
            menu.invoke()
            root.update()
            self.assertFalse(find("咖啡店").winfo_ismapped())
            menu.invoke()
            root.update()
            self.assertTrue(find("咖啡店").winfo_ismapped())
            combo=next(w for w in widgets if isinstance(w,main.ttk.Combobox))
            from scheduling import Timer
            scoped=main.Timetable(main.Preferences().path.parent)
            other=scoped.store(Timer("仅检查活跃度",7,30,"0123456",enabled=False))
            def accounts_dialog():
                with patch.object(tk.Menu,"tk_popup",lambda menu,*args:menu.invoke("管理账号…")):
                    next(w for w in walk(root) if isinstance(w,tk.Button) and w.cget("text")=="管理 ▾" and w.winfo_ismapped()).invoke()
                root.update()
                return root.grab_current()
            def account_click(dlg,text):
                next(w for w in walk(dlg) if isinstance(w,tk.Button) and w.cget("text")==text).invoke()
                root.update()
            acc=accounts_dialog()
            from accounts import fingerprint
            with patch("account_ui.activate_game",return_value=1),patch("account_ui.detect_current",return_value=(fingerprint("123456789012"),"9012")):
                account_click(acc,"从游戏读取")
                deadline=time.monotonic()+2
                while time.monotonic()<deadline and not any("尾号 9012" in w.cget("text") for w in walk(acc) if isinstance(w,tk.Label)):
                    root.update()
                    time.sleep(.02)
                self.assertTrue(any("尾号 9012" in w.cget("text") for w in walk(acc) if isinstance(w,tk.Label)))
                self.assertFalse(main.Preferences().plan.account)
                account_click(acc,"取消")
                self.assertFalse(main.Preferences().accounts)
            acc=accounts_dialog()
            alias,uid=[w for w in walk(acc) if isinstance(w,main.ttk.Entry)]
            alias.insert(0,"测试账号")
            uid.insert(0,"123456789012")
            account_click(acc,"添加或更新")
            account_click(acc,"保存选择")
            saved=main.Preferences()
            self.assertTrue(saved.plan.account)
            self.assertNotIn("123456789012",saved.path.read_text("utf8"))
            with patch.object(main,"activate_game",return_value=1),patch.object(main,"needs_admin",return_value=False),patch.object(main,"verify_account",side_effect=ValueError("账号不符")) as verify,patch.object(main,"run_builtin") as forbidden:
                find("开始执行").invoke()
                deadline=time.monotonic()+3
                while time.monotonic()<deadline and str(combo.cget("state"))=="disabled":
                    root.update()
                    time.sleep(.02)
                verify.assert_called_once()
                forbidden.assert_not_called()
                self.assertIn("账号不符",main.History().rows[0]["log"])
            acc=accounts_dialog()
            account_click(acc,"移除账号")
            with patch.object(main.messagebox,"askyesno",return_value=True):
                account_click(acc,"保存选择")
            self.assertFalse(main.Preferences().plan.account)
            from cooldowns import Cooldowns
            cd=Cooldowns(main.Preferences().path.parent)
            for name in ("activity","coin"):
                cd.complete(name,lambda _:None)
            with patch.object(tk.Menu,"tk_popup",lambda menu,*args:menu.invoke("查看路线 CD…")):
                next(w for w in walk(root) if isinstance(w,tk.Button) and w.cget("text")=="管理 ▾" and w.winfo_ismapped()).invoke()
            root.update()
            overview=root.grab_current()
            routes=next(w for w in walk(overview) if isinstance(w,main.ttk.Treeview))
            self.assertEqual(set(routes.get_children()),{"activity","coin"})
            routes.selection_set(("activity","coin"))
            root.update()
            mode=[w for w in walk(overview) if isinstance(w,main.ttk.Combobox)][1]
            mode.current(1)
            mode.event_generate("<<ComboboxSelected>>")
            root.update()
            def route_btn(text):
                next(w for w in walk(overview) if isinstance(w,tk.Button) and w.cget("text")==text).invoke()
                root.update()
            route_btn("应用规则")
            self.assertTrue(cd.cooling("coin",lambda _:None))
            search=next(w for w in walk(overview) if type(w)==main.ttk.Entry)
            search.insert(0,"活跃")
            root.update()
            self.assertEqual(routes.get_children(),("activity",))
            with patch.object(main.messagebox,"askyesno",return_value=True):
                route_btn("清除列表中全部")
            self.assertTrue(cd.status("coin")[2])
            self.assertFalse(cd.status("activity")[2])
            route_btn("关闭")
            cd.clear(["coin"])
            cd.configure(["activity","coin"],"关闭",0)
            find("定时与热键").invoke()
            root.update()
            popup=root.grab_current()
            def dialog_button(win,title):
                next(w for w in walk(win) if isinstance(w,main.ttk.Button) and w.cget("text")==title).invoke()
                root.update()
            view=next(w for w in walk(popup) if isinstance(w,main.ttk.Treeview))
            self.assertFalse(view.get_children())
            dialog_button(popup,"新建定时任务")
            editor=root.grab_current()
            source=next(w for w in walk(editor) if isinstance(w,main.ttk.Combobox))
            self.assertEqual(source.get(),"每日一条龙")
            self.assertTrue(source.instate(["disabled"]))
            dialog_button(editor,"保存")
            self.assertEqual(root.grab_current(),popup)
            self.assertEqual(len(view.get_children()),1)
            dialog_button(popup,"启用 / 暂停")
            self.assertTrue(all(not t.enabled for _,t,_,_ in scoped.entries()))
            with patch.object(main.messagebox,"askyesno",return_value=True):
                dialog_button(popup,"删除")
            self.assertEqual([i for i,*_ in scoped.entries()],[other])
            scoped.delete(other)
            dialog_button(popup,"修改热键")
            editor=root.grab_current()
            field=next(w for w in walk(editor) if isinstance(w,main.ttk.Entry))
            field.focus_force()
            root.update()
            field.event_generate("<Control-j>")
            root.update()
            dialog_button(editor,"保存")
            self.assertEqual(root.grab_current(),popup)
            self.assertEqual(main.Preferences().keys["profile:每日一条龙"],("窗口","Ctrl+J"))
            dialog_button(popup,"完成")
            combo.current(1)
            root.update()
            combo.focus_force()
            root.update()
            with patch.object(main.messagebox,"askokcancel",return_value=False) as confirm,patch.object(main,"activate_game",side_effect=AssertionError):
                combo.event_generate("<Control-j>")
                root.update()
                self.assertIn("每日一条龙",confirm.call_args.args[1])
                self.assertEqual(combo.get(),"仅检查活跃度")
            combo.current(0)
            root.update()
            find("定时与热键").invoke()
            root.update()
            popup=root.grab_current()
            dialog_button(popup,"修改热键")
            editor=root.grab_current()
            dialog_button(editor,"清除")
            dialog_button(editor,"保存")
            dialog_button(popup,"完成")
            combo.current(1)
            root.update()
            checks=[w for w in widgets if isinstance(w,main.ttk.Checkbutton) and w.winfo_ismapped() and w.cget("text")!="下次手动内置任务截图"]
            self.assertEqual([w.instate(["selected"]) for w in checks],[True,False,False,False])
            checks[1].invoke()
            root.update()
            self.assertTrue(checks[1].instate(["selected"]))
            combo.current(0)
            root.update()
            find("硬币记导航").event_generate("<Button-1>")
            root.update()
            self.assertTrue(any(isinstance(w,tk.Label) and w.cget("text")=="传送目标" for w in walk(root)))
            def mock_start(button_text):
                target=next(w for w in walk(root) if isinstance(w,tk.Button) and w.winfo_ismapped() and w.cget("text")==button_text)
                with patch.object(main,"activate_game",return_value=1),patch.object(main,"needs_admin",return_value=False),patch.object(main,"run_builtin") as run:
                    target.invoke()
                    deadline=time.monotonic()+3
                    while time.monotonic()<deadline and str(combo.cget("state"))=="disabled":
                        root.update()
                        time.sleep(.02)
                    run.assert_called_once()
                    return run.call_args.kwargs["plan"]
            find("进入副本").event_generate("<Button-1>")
            root.update()
            find("高级设置").invoke()
            root.update()
            advanced=root.grab_current()
            options=[w for w in walk(advanced) if isinstance(w,main.ttk.Combobox)]
            seconds=[w for w in walk(advanced) if isinstance(w,main.ttk.Spinbox)]
            tabs=[w for w in walk(advanced) if isinstance(w,tk.Checkbutton)]
            apply=next(w for w in walk(advanced) if isinstance(w,tk.Button) and w.cget("text")=="保存设置")
            self.assertEqual(len(options),9)
            options=options[1:]
            self.assertTrue(seconds[2].instate(["disabled"]))
            options[4].current(1)
            seconds[2].set(4)
            root.update()
            self.assertEqual(apply.cget("state"),"disabled")
            seconds[2].set(25)
            options[5].current(1)
            options[3].current(2)
            root.update()
            tabs[1].invoke()
            apply.invoke()
            root.update()
            profile=main.Preferences().plan
            self.assertEqual(profile.stage_waits,(0,0,25,0))
            self.assertEqual(profile.reselect_tabs,(False,True))
            self.assertEqual(profile.stage_retries,(0,2,1,0))
            self.assertTrue(find("高级设置  25 秒 × 2").winfo_ismapped())
            find("撤销").invoke()
            root.update()
            self.assertFalse(main.Preferences().plan.wait_summary)
            find("高级设置").invoke()
            root.update()
            advanced=root.grab_current()
            def wait_click(dlg,text):
                next(w for w in walk(dlg) if isinstance(w,tk.Button) and w.cget("text")==text).invoke()
                root.update()
            wait_click(advanced,"新建方案")
            editor=root.grab_current()
            next(w for w in walk(editor) if isinstance(w,main.ttk.Entry) and not isinstance(w,main.ttk.Spinbox)).insert(0,"高延迟")
            next(w for w in walk(editor) if isinstance(w,main.ttk.Spinbox)).set(28)
            wait_click(editor,"确定")
            wait_click(advanced,"应用到四项")
            wait_click(advanced,"保存设置")
            saved=main.Preferences()
            self.assertEqual(saved.plan.wait_sources,("高延迟",)*4)
            self.assertEqual(saved.plan.stage_waits,(28,)*4)
            find("撤销").invoke()
            root.update()
            self.assertFalse(main.Preferences().wait_library)
            find("真红 3 号位  ›").invoke()
            root.update()
            dialog=root.grab_current()
            def combo_click(title):
                next(w for w in walk(dialog) if isinstance(w,tk.Button) and w.cget("text")==title).invoke()
                root.update()
            combo_click("仅普攻")
            combo_click("＋ Q")
            combo_click("左移")
            limit=next(w for w in walk(dialog) if isinstance(w,main.ttk.Spinbox))
            limit.set(4)
            root.update()
            self.assertEqual(str(next(w for w in walk(dialog) if isinstance(w,tk.Button) and w.cget("text")=="保存策略").cget("state")),"disabled")
            limit.set(1)
            root.update()
            combo_click("保存策略")
            saved=main.Preferences().plan
            self.assertEqual(saved.rotation,"自定义")
            self.assertFalse(saved.combat)
            self.assertEqual(saved.rotation_keys[0],"Q")
            self.assertEqual(saved.walk,1)
            find("撤销").invoke()
            root.update()
            self.assertEqual(main.Preferences().plan.rotation,"真红 3 号位")
            self.assertTrue(mock_start("识别预览").enter)
            find("快速运行").event_generate("<Button-1>")
            root.update()
            search=next(w for w in walk(root) if isinstance(w,tk.Entry) and w.winfo_ismapped())
            search.insert(0,"硬币记")
            root.update()
            def quick_button(title):
                return next(w for w in walk(root) if isinstance(w,tk.Button) and w.winfo_ismapped() and w.cget("text")==title)
            quick_button("☆").invoke()
            root.update()
            self.assertEqual(main.Preferences().pinned,["travel"])
            quick_button("设置").invoke()
            root.update()
            inputs=[w for w in walk(root) if isinstance(w,main.ttk.Entry) and w.winfo_ismapped()]
            inputs[0].insert(0,"99")
            quick_button("保存").invoke()
            root.update()
            search.focus_force()
            root.update()
            with patch.object(main.messagebox,"askokcancel",return_value=False) as confirm,patch.object(main,"activate_game",side_effect=AssertionError):
                search.event_generate("<Return>")
                root.update()
                confirm.assert_called_once()
            self.assertEqual(main.Preferences().recent,[])
            nav=mock_start("仅导航")
            self.assertEqual((nav.enabled(),nav.reserve),(["travel"],99))
            self.assertEqual(main.Preferences().recent,["travel"])
            quick_button("清空").invoke()
            root.update()
            self.assertEqual(mock_start("立即检查").enabled(),["activity"])
            self.assertEqual(len(main.History().rows),4)
            def show(page):
                find(page).event_generate("<Button-1>")
                root.update()
            def click(text,window=root):
                btn=next(w for w in walk(window) if isinstance(w,main.ttk.Button) and w.winfo_ismapped() and w.cget("text")==text)
                btn.invoke()
                root.update()
            show("启动")
            with patch.object(main,"activate_game",return_value=42),patch.object(main,"capture_test",return_value="预览") as capture,patch.object(main,"run_builtin") as run:
                find("测试捕获").invoke()
                deadline=time.monotonic()+3
                while time.monotonic()<deadline and str(combo.cget("state"))=="disabled":
                    root.update()
                    time.sleep(.02)
                capture.assert_called_once()
                run.assert_not_called()
            banner=next(w for w in walk(root) if isinstance(w,tk.Canvas) and w.winfo_ismapped() and w.find_withtag("docs"))
            x,y=banner.coords("docs")
            banner.event_generate("<Motion>",x=int(x)+8,y=int(y))
            banner.event_generate("<Button-1>",x=int(x)+8,y=int(y))
            root.update()
            doc=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel) and w.title()=="异环助手 · 使用说明")
            self.assertIn("硬币记",next(w for w in walk(doc) if isinstance(w,tk.Text)).get("1.0","end"))
            doc.destroy()
            show("每日任务")
            find("完成后").event_generate("<Button-1>")
            root.update()
            option=next(w for w in walk(root) if isinstance(w,tk.Radiobutton) and w.cget("text")=="打开运行日志")
            option.invoke()
            root.update()
            self.assertEqual(main.Preferences().plan.finish,"打开运行日志")
            show("通知设置")
            def notify_toggle():
                text=find("启用 Windows 通知")
                switch=next(w for w in text.master.winfo_children() if isinstance(w,tk.Canvas))
                switch.event_generate("<Button-1>")
                root.update()
            with patch("notifications.WindowsChannel.send") as send:
                quick_button("发送测试通知").invoke()
                self.assertEqual(send.call_args.args[0].event,"测试")
            self.assertFalse(main.Preferences().notifications.enabled)
            notify_toggle()
            quick_button("全选").invoke()
            self.assertEqual(len(main.Preferences().notifications.events),8)
            quick_button("取消选择").invoke()
            self.assertTrue(main.Preferences().notifications.accepts("已跳过"))
            show("每日任务")
            shot_toggle=next(w for w in walk(root) if isinstance(w,main.ttk.Checkbutton) and w.cget("text")=="下次手动内置任务截图")
            shot_toggle.invoke()
            def simulate(*args,**kwargs):
                import numpy as np
                kwargs["images"].capture(np.zeros((720,1280,4),np.uint8))
                kwargs["balance"]("28/360")
                kwargs["progress"](1,"硬币记入口")
                kwargs["progress"](2,"本性像素不足")
                return "已跳过"
            with patch("notifications.WindowsChannel.send") as send,patch.object(main,"activate_game",return_value=1),patch.object(main,"needs_admin",return_value=False),patch.object(main,"run_builtin",side_effect=simulate):
                launch=find("开始执行")
                launch.invoke()
                self.assertEqual(launch.cget("text"),"停止运行")
                deadline=time.monotonic()+2
                while time.monotonic()<deadline and str(combo.cget("state"))=="disabled":
                    root.update()
                    time.sleep(.02)
                self.assertEqual(launch.cget("text"),"开始执行")
                self.assertFalse(launch.winfo_ismapped())
                self.assertTrue(find("已跳过 · 本性像素不足"))
                self.assertFalse(shot_toggle.instate(["selected"]))
                hist=main.History()
                photos=main.run_images.files(hist.path.parent,hist.rows[0]["images"])
                self.assertEqual(len(photos),1)
                gallery=main.run_images.gallery(root,photos)
                root.update()
                gallery.destroy()
                send.assert_called_once()
                notice=send.call_args.args[0]
                self.assertEqual(notice.event,"已跳过")
                self.assertIn("本性像素不足",notice.text)
                self.assertIn("28/360",notice.detail)
            show("通知设置")
            notify_toggle()
            show("每日任务")
            find("撤销").invoke()
            self.assertEqual(main.Preferences().plan.finish,"停留当前页")
            show("快捷键")
            from hotkeys import GlobalKeys
            import win32gui
            inbox=[]
            receiver=GlobalKeys(root,inbox.append)
            try:
                receiver.replace({"preview":("全局","Ctrl+Alt+Shift+F3")})
                win32gui.PostMessage(receiver.hwnd,0x0312,100,(114<<16)|7)
                deadline=time.monotonic()+1
                while not inbox and time.monotonic()<deadline:
                    root.update()
                    time.sleep(.01)
                self.assertEqual(inbox,["preview"])
            finally:
                receiver.close()
            search_keys=next(w for w in walk(root) if isinstance(w,main.ttk.Entry) and w.winfo_ismapped())
            search_keys.insert(0,"运行日志")
            root.update()
            key_tree=next(w for w in walk(root) if isinstance(w,main.ttk.Treeview) and w.winfo_ismapped())
            self.assertEqual(key_tree.get_children(),("窗口导航",))
            key_tree.selection_set("logs")
            click("修改按键")
            dialog=root.grab_current()
            capture=next(w for w in walk(dialog) if isinstance(w,main.ttk.Entry))
            capture.focus_force()
            root.update()
            capture.event_generate("<Control-j>")
            root.update()
            click("保存",dialog)
            self.assertEqual(main.Preferences().keys["logs"],("窗口","Ctrl+J"))
            search_keys.focus_force()
            root.update()
            search_keys.event_generate("<Control-l>")
            root.update()
            self.assertTrue(search_keys.winfo_ismapped())
            search_keys.event_generate("<Control-j>")
            root.update()
            self.assertFalse(search_keys.winfo_ismapped())
            show("快捷键")
            with patch.object(main.messagebox,"askyesno",return_value=True):
                click("恢复默认")
            self.assertEqual(main.Preferences().keys["logs"],("窗口","Ctrl+L"))
            show("悬浮小窗")
            style_fields=[w for w in walk(root) if isinstance(w,main.ttk.Combobox) and w.winfo_ismapped()]
            self.assertEqual(len(style_fields),6)
            style_fields[0].current(3)
            style_fields[0].event_generate("<<ComboboxSelected>>")
            root.update()
            self.assertEqual(main.Preferences().display.corner,"右上")
            with patch("floating.find_game",side_effect=main.Stopped):
                quick_button("调整位置大小").invoke()
                root.update()
                editor=root.grab_current()
                self.assertEqual(editor.title(),"调整日志遮罩")
                editor.event_generate("<Button-3>",x=50,y=30)
                root.update()
                self.assertTrue(main.Preferences().display.layout)
                self.assertEqual(style_fields[0].get(),"自定义")
                quick_button("重置位置").invoke()
                root.update()
                self.assertFalse(main.Preferences().display.layout)
                quick_button("调整位置大小").invoke()
                root.update()
                editor=root.grab_current()
                next(w for w in walk(editor) if isinstance(w,tk.Button) and w.cget("text")=="取消").invoke()
                root.update()
                self.assertFalse(main.Preferences().display.layout)
            for title in ("显示边框","运行耗时","最近识别页面","窗口分辨率"):
                next(w for w in walk(root) if isinstance(w,tk.Checkbutton) and w.winfo_ismapped() and w.cget("text")==title).invoke()
            style=main.Preferences().display
            self.assertTrue(style.elapsed and style.resolution and style.stage and style.border)
            for name in ("预览日志","恢复默认","隐藏预览"):
                quick_button(name).invoke()
                root.update()
            self.assertEqual(main.Preferences().display.corner,"左下")
            show("实时触发")
            def listen(rules,threshold,preview,stop,log,handle):
                self.assertTrue(preview)
                self.assertFalse(rules.interactive)
                log("模拟监听")
            with patch.object(main,"activate_game",return_value=1),patch.object(main,"monitor",side_effect=listen) as monitor:
                find("只读预览").invoke()
                deadline=time.monotonic()+3
                while time.monotonic()<deadline and str(combo.cget("state"))=="disabled":
                    root.update()
                    time.sleep(.02)
                monitor.assert_called_once()
                self.assertTrue(monitor.call_args.args[2])
            show("定时运行")
            table=main.Timetable(main.Preferences().path.parent)
            click("新建计划")
            click("保存",root.grab_current())
            self.assertTrue(table.entries()[0][1].preview)
            click("跳过 / 恢复一次")
            self.assertTrue(table.entries()[0][1].skip)
            click("跳过 / 恢复一次")
            self.assertFalse(table.entries()[0][1].skip)
            click("编辑")
            dlg=root.grab_current()
            next(w for w in walk(dlg) if isinstance(w,main.ttk.Radiobutton) and w.cget("text")=="指定日期").invoke()
            [w for w in walk(dlg) if isinstance(w,main.ttk.Combobox)][1].current(1)
            click("保存",dlg)
            self.assertTrue(table.entries()[0][1].once)
            self.assertEqual(table.entries()[0][1].grace,5)
            click("七天预览")
            dlg=root.grab_current()
            agenda=next(w for w in walk(dlg) if isinstance(w,main.ttk.Treeview))
            self.assertEqual(len(agenda.get_children()),1)
            click("关闭",dlg)
            scheduled=[]
            def simulate_clock(db,now,dispatch,previous=None):
                with patch.object(main,"find_game",return_value=42),patch.object(main.gui,"GetForegroundWindow",return_value=42),patch.object(main.gui,"IsIconic",return_value=False),patch.object(main,"activate_game",side_effect=AssertionError),patch.object(main,"run_builtin",side_effect=lambda *a,**k:scheduled.append(k["plan"])):
                    from scheduling import Item,Rules
                    fixture=main.Preferences()
                    fixture.trees["定时测试"]=[Item("profile",fixture.current)]
                    fixture.rules["定时测试"]=Rules(86,32)
                    fixture.save()
                    result=dispatch("定时测试",True,"tree")
                    self.assertEqual(result,"已启动预览")
                    self.assertIn("已有任务",dispatch(main.Preferences().current,True))
                    until=time.monotonic()+1
                    while not scheduled and time.monotonic()<until:
                        time.sleep(.01)
                return []
            with patch.object(main.Timetable,"poll",simulate_clock),patch.object(main,"datetime",wraps=main.datetime) as clock:
                clock.now.return_value=main.datetime.now().replace(year=2040)
                until=time.monotonic()+2.5
                while not scheduled and time.monotonic()<until:
                    root.update()
                    time.sleep(.03)
            self.assertEqual(len(scheduled),1)
            self.assertEqual((scheduled[0].reserve,scheduled[0].timeout),(86,32))
            click("启用 / 暂停")
            self.assertFalse(table.entries()[0][1].enabled)
            click("编辑")
            dialog=root.grab_current()
            profile=next(w for w in walk(dialog) if isinstance(w,main.ttk.Combobox))
            profile.current(1)
            click("保存",dialog)
            self.assertEqual(table.entries()[0][1].profile,"仅检查活跃度")
            with patch.object(main.messagebox,"askyesno",return_value=True):
                click("删除")
            self.assertEqual(table.entries(),[])
            show("任务计划")
            with patch.object(tk.Menu,"tk_popup",lambda menu,*args:menu.invoke(0)):
                click("添加任务 ▾")
            click("共享设置")
            rule_dialog=root.grab_current()
            fields=[w for w in walk(rule_dialog) if isinstance(w,main.ttk.Entry)]
            fields[0].insert(0,"75")
            fields[1].insert(0,"30")
            click("保存",rule_dialog)
            self.assertEqual(main.Preferences().rules["默认计划"].reserve,75)
            click("预览计划")
            preview=root.grab_current()
            listing=next(w for w in walk(preview) if isinstance(w,main.ttk.Treeview))
            self.assertEqual(len(listing.get_children()),1)
            self.assertIn("115",str(listing.item(listing.get_children()[0],"values")))
            dates=next(w for w in walk(preview) if isinstance(w,main.ttk.Combobox))
            dates.current(1)
            dates.event_generate("<<ComboboxSelected>>")
            root.update()
            future=root.grab_current()
            self.assertNotEqual(preview,future)
            self.assertTrue(next(w for w in walk(future) if isinstance(w,main.ttk.Button) and w.cget("text")=="开始执行").instate(["disabled"]))
            click("关闭",future)
            with patch.object(main,"activate_game",return_value=1),patch.object(main,"needs_admin",return_value=False),patch.object(main,"run_daily") as rec,patch.object(main,"run_builtin") as run,patch.object(main.messagebox,"askokcancel",return_value=True):
                click("执行计划")
                deadline=time.monotonic()+3
                while time.monotonic()<deadline and str(combo.cget("state"))=="disabled":
                    root.update()
                    time.sleep(.02)
                rec.assert_not_called()
                run.assert_called_once()
                actual=run.call_args.kwargs["plan"]
                self.assertEqual((actual.threshold,actual.timeout),(115,30))
                self.assertEqual(main.Preferences().plan.reserve,0)
            tasktree=next(w for w in walk(root) if isinstance(w,main.ttk.Treeview) and w.winfo_ismapped())
            def choose(menu,*args):
                menu.invoke("复制子树" if tasktree.get_children() else "粘贴")
            with patch.object(tk.Menu,"tk_popup",choose):
                tasktree.event_generate("<Button-3>",x=40,y=tasktree.bbox("0")[1]+5)
                root.update()
                click("删除")
                blank=next(w for w in walk(tasktree) if isinstance(w,tk.Label))
                blank.event_generate("<Button-3>",x=3,y=3)
                root.update()
            self.assertEqual(len(main.Preferences().sequence),1)
            click("复制")
            self.assertEqual(len(main.Preferences().sequence),2)
            click("预览计划")
            dialog=root.grab_current()
            start=next(w for w in walk(dialog) if isinstance(w,main.ttk.Button) and w.cget("text")=="开始执行")
            self.assertTrue(start.instate(["disabled"]))
            click("关闭",dialog)
            click("撤销")
            self.assertEqual(len(main.Preferences().sequence),1)
            click("启停")
            self.assertFalse(main.Preferences().sequence[0].enabled)
            click("删除")
            self.assertEqual(main.Preferences().sequence,[])
            with patch.object(main.simpledialog,"askstring",return_value="周末"):
                click("新建")
            self.assertEqual(main.Preferences().active_tree,"周末")
            with patch.object(main.simpledialog,"askstring",return_value="第一组"),patch.object(main.simpledialog,"askinteger",return_value=2),patch.object(tk.Menu,"tk_popup",lambda menu,*args:menu.invoke(2)):
                click("添加任务 ▾")
            with patch.object(tk.Menu,"tk_popup",lambda menu,*args:menu.invoke(0)):
                click("添加任务 ▾")
            node=main.Preferences().sequence[0]
            self.assertEqual((node.name,node.repeat,node.children[0].name),("第一组",2,"每日一条龙"))
            with patch.object(tk.Menu,"tk_popup",lambda menu,*args:menu.invoke("引用 · 默认计划")):
                click("添加任务 ▾")
            root.update()
            row=tasktree.selection()[0]
            with patch.object(tk.Menu,"tk_popup",lambda menu,*args:menu.invoke("打开引用计划")):
                tasktree.event_generate("<Button-3>",x=50,y=tasktree.bbox(row)[1]+5)
                root.update()
            self.assertEqual(main.Preferences().active_tree,"默认计划")
            with patch.object(tk.Menu,"tk_popup",lambda menu,*args:menu.invoke(4)):
                click("管理 ▾")
            self.assertEqual(main.Preferences().active_tree,"周末")
            self.assertEqual(tasktree.selection(),(row,))
            show("每日任务")
            with patch.object(tk.Menu,"tk_popup",lambda menu,*args:menu.invoke(4)):
                next(w for w in walk(root) if isinstance(w,tk.Button) and w.cget("text")=="管理 ▾" and w.winfo_ismapped()).invoke()
                root.update()
            dialog=root.grab_current()
            self.assertIsNotNone(dialog)
            options=[w for w in walk(dialog) if isinstance(w,main.ttk.Checkbutton)]
            self.assertEqual(len(options),4)
            for w in options:
                self.assertTrue(w.winfo_ismapped())
                self.assertLessEqual(w.winfo_rootx()+w.winfo_reqwidth(),dialog.winfo_rootx()+dialog.winfo_width())
                w.invoke()
            next(w for w in walk(dialog) if isinstance(w,tk.Button) and w.cget("text")=="保存").invoke()
            plan=main.Preferences().plan
            self.assertTrue(plan.claim_activity and plan.approach and plan.combat and plan.souvenir)
            self.assertFalse(plan.auto_payout)
            show("战斗与领奖")
            quick_button("手动确认  ›").invoke()
            root.update()
            dialog=root.grab_current()
            payout=next(w for w in walk(dialog) if isinstance(w,main.ttk.Combobox))
            payout.current(3)
            nums=[w for w in walk(dialog) if isinstance(w,main.ttk.Spinbox)]
            self.assertEqual(len(nums),4)
            nums[2].set(3)
            nums[3].set(120)
            next(w for w in walk(dialog) if isinstance(w,tk.Checkbutton) and w.cget("text")=="结算后尝试退出").invoke()
            root.update()
            self.assertTrue(any(isinstance(w,tk.Label) and "预计消耗" in w.cget("text") for w in walk(dialog)))
            save_button=next(w for w in walk(dialog) if isinstance(w,tk.Button) and w.cget("text")=="保存")
            with patch.object(main.messagebox,"askokcancel",return_value=False) as ask:
                save_button.invoke()
                ask.assert_called_once()
                self.assertFalse(main.Preferences().plan.auto_payout)
            with patch.object(main.messagebox,"askokcancel",return_value=True):
                save_button.invoke()
                root.update()
                self.assertTrue(main.Preferences().plan.auto_payout)
                self.assertEqual(main.Preferences().plan.rounds,3)
                self.assertTrue(main.Preferences().plan.leave)
            quick_button("撤销").invoke()
            root.update()
            self.assertFalse(main.Preferences().plan.auto_payout)
            show("独立任务")
            original=main.Preferences().plan
            self.assertEqual(mock_start("预览").enabled(),["activity"])
            def solo_control(cls, title):
                return next(w for w in walk(root) if isinstance(w,cls) and w.winfo_ismapped() and w.cget("text")==title)
            solo_control(tk.Checkbutton,"辅助战斗").invoke()
            root.update()
            self.assertTrue(solo_control(tk.Label,"实验选项已开启 · 辅助战斗").winfo_ismapped())
            strategy=next(w for w in walk(root) if isinstance(w,main.ttk.Combobox) and w.winfo_ismapped())
            strategy.set("仅普攻")
            solo_control(tk.Button,"保存").invoke()
            self.assertEqual(main.Preferences().solo["enter"]["rotation"],"仅普攻")
            self.assertTrue(main.Preferences().solo["enter"]["combat"])
            self.assertEqual(main.Preferences().plan,original)
            with patch.object(main.messagebox,"askokcancel",return_value=False) as ask,patch.object(main,"activate_game",side_effect=AssertionError):
                [w for w in walk(root) if isinstance(w,tk.Button) and w.winfo_ismapped() and w.cget("text")=="启动"][2].invoke()
                ask.assert_called_once()
            solo_control(tk.Button,"恢复默认").invoke()
            self.assertFalse(main.Preferences().solo["enter"]["combat"])
            for title in ("每日活跃度","硬币记导航","挑战结算","硬币记 VI · 进入与战斗"):
                solo_control(tk.Label,title).event_generate("<Button-1>")
                root.update()
                self.assertTrue(solo_control(tk.Button,"保存").winfo_ismapped())
            root.destroy()
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        with patch("daily.ROOT",Path(folder.name)),patch("plans.ROOT",Path(folder.name)),patch.object(main.messagebox,"showinfo",side_effect=AssertionError),patch.object(tk.Tk,'mainloop',inspect),patch.object(main,'find_game',side_effect=main.Stopped):
            # Exercise the original manual settings editor with a saved custom profile.
            prefs=main.Preferences()
            prefs.plans[prefs.current]=main.Plan(rotation="真红 3 号位")
            prefs.save()
            main.main()

if __name__=='__main__':
    unittest.main()

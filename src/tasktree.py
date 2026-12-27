"""Named task trees. Edits replace immutable nodes, so copies and undo are independent."""
from dataclasses import replace
from plans import valid_name
from scheduling import Item,Rules,compile_order
from datetime import date


def walk(items,path=(),enabled=True):
    for i,node in enumerate(items):
        sub=path+(i,)
        active=enabled and node.enabled
        yield sub,node,active
        yield from walk(node.children,sub,active)


def rename_nodes(nodes,kind,old,new):
    return [replace(n,name=new if n.kind==kind and n.name==old else n.name,
                    children=tuple(rename_nodes(n.children,kind,old,new))) for n in nodes]


def validate(trees):
    done=set()
    def visit(name,parents):
        if name in parents:
            raise ValueError("计划不能循环引用："+" → ".join((*parents,name)))
        if name not in trees:
            raise ValueError(f"引用的计划不存在：{name}")
        if name in done:
            return
        if len(parents)>24:
            raise ValueError("计划引用层数过多")
        for path,n,_ in walk(trees[name]):
            if len(path)>12:
                raise ValueError("分组嵌套过深")
            if n.kind=="link":
                visit(n.name,parents+(name,))
        done.add(name)
    for name in trees:
        visit(name,())


def expand(trees,name,start=(),trace=None,*,rules=None,day=None):
    rules=rules or {}
    weekday=str((day or date.today()).weekday())
    root=rules.get(name,Rules())
    validate(trees)
    budget=2000
    results=[]
    def traverse(items,skip,source,parent):
        nonlocal budget
        if skip and (skip[0]<0 or skip[0]>=len(items)):
            raise ValueError("所选任务不存在")
        for i,n in enumerate(items):
            if skip and i<skip[0]:
                continue
            here=skip and i==skip[0]
            budget-=1
            if budget<0:
                raise ValueError("计划展开后过长，请减少重复次数或引用")
            local=n.rules
            allowed=weekday in local.days
            if n.kind=="link":
                linked=rules.get(n.name,Rules())
                allowed=allowed and weekday in linked.days
                parent_rules=linked.inherit(parent)
            else:
                parent_rules=parent
            if not n.enabled or not allowed:
                if trace is not None:
                    trace.append((source,n,None))
                if here:
                    raise ValueError("所选任务或上级分组今日不执行" if n.enabled else "请先启用选中项及其上级分组")
                continue
            effective=local.inherit(parent_rules)
            if n.kind=="group":
                for step in range(n.repeat):
                    traverse(n.children,skip[1:] if here and not step else (),source+(f"{n.name} {step+1}/{n.repeat}",),effective)
            elif n.kind=="link":
                traverse(trees[n.name],(),source+(n.name,),effective)
            else:
                n=replace(n,rules=effective)
                results.append(n)
                if trace is not None:
                    trace.append((source,n,len(results)))
                if len(results)>100:
                    raise ValueError("单次执行最多 100 项，请缩短清单")
    if weekday not in root.days:
        raise ValueError("计划未安排在今天执行")
    traverse(trees[name],start,(name,),root)
    return results


def branch(nodes,path):
    for idx in path:
        node=nodes[idx]
        if node.kind!="group":
            raise ValueError("只能移入分组")
        nodes=node.children
    return list(nodes)


def splice(nodes,parent,index,count,insert=()):
    new=list(nodes)
    if not parent:
        new[index:index+count]=insert
    else:
        i=parent[0]
        if new[i].kind!="group":
            raise ValueError("目标不是分组")
        new[i]=replace(new[i],children=tuple(splice(new[i].children,parent[1:],index,count,insert)))
    return new


class Editor:
    def __init__(self,prefs):
        self.db=prefs
        self.clip=None
        self.history={}
        self.future={}

    def reset(self):
        self.clip=None
        self.history.clear()
        self.future.clear()

    def references(self):
        return [(name,path) for name,nodes in self.db.trees.items()
                for path,node,_ in walk(nodes) if node.kind=="link" and node.name==self.name]

    @property
    def name(self):
        return self.db.active_tree

    @property
    def items(self):
        return self.db.sequence

    def select(self,name):
        if name not in self.db.trees:
            raise ValueError("计划不存在")
        self.db.active_tree=name

    def manage(self,action,name=None):
        trees=self.db.trees
        old=self.name
        if action=="删除":
            if len(trees)==1:
                raise ValueError("至少保留一份任务计划")
            for k,items in trees.items():
                if any(n.kind=="link" and n.name==old for _,n,_ in walk(items)):
                    raise ValueError(f"请先从「{k}」移除对本计划的引用")
            del trees[old]
            self.select(next(iter(trees)))
        else:
            name=valid_name(name)
            if name in trees:
                raise ValueError("计划名称已存在")
            if action=="重命名":
                self.db.trees={name if k==old else k:rename_nodes(v,"link",old,name)
                               for k,v in trees.items()}
            elif action in ("新建","复制"):
                trees[name]=list(self.items) if action=="复制" else []
            else:
                raise ValueError("操作无效")
            self.select(name)
        if action in ("复制","重命名") and old in self.db.rules:
            self.db.rules[name]=self.db.rules[old]
        if action in ("删除","重命名"):
            self.db.rules.pop(old,None)
            self.db.update_shortcuts("tree",old,name if action=="重命名" else None)
        if action=="重命名" and self.clip:
            self.clip=rename_nodes([self.clip],"link",old,name)[0]
        if action=="删除" and self.clip and any(n.kind=="link" and n.name==old for _,n,_ in walk([self.clip])):
            self.clip=None
        if action in ("删除","重命名"):
            self.history.clear()
            self.future.clear()

    @property
    def rules(self):
        return self.db.rules.get(self.name,Rules())

    def set_rules(self,path,rules):
        if path:
            node=branch(self.items,path[:-1])[path[-1]]
            return self.change("编辑",path,replace(node,rules=rules))
        self.commit(self.items)
        self.db.rules[self.name]=rules
        return ()

    def commit(self,items,focus=()):
        validate({**self.db.trees,self.name:items})
        self.history[self.name]=(self.history.get(self.name,[])+[(self.items,focus,self.rules)])[-30:]
        self.future.pop(self.name,None)
        self.db.sequence=items

    def change(self,action,path=(),item=None):
        if action in ("撤销","重做"):
            before,after=(self.history,self.future) if action=="撤销" else (self.future,self.history)
            stack=before.get(self.name)
            if not stack:
                return path
            old,focus,rules=stack[-1]
            validate({**self.db.trees,self.name:old})
            stack.pop()
            after.setdefault(self.name,[]).append((self.items,path,self.rules))
            self.db.rules[self.name]=rules
            self.db.sequence=old
            return focus
        if action=="粘贴":
            if self.clip is None:
                raise ValueError("请先复制子树")
            return self.change("添加",path,self.clip)
        parent=path[:-1]
        siblings=branch(self.items,parent)
        idx=path[-1] if path else len(siblings)
        node=siblings[idx] if path else None
        if action=="添加":
            if node and node.kind=="group":
                parent,idx=path,len(node.children)
            elif node:
                idx+=1
            self.commit(splice(self.items,parent,idx,0,[item]),path)
            return parent+(idx,)
        if node is None:
            raise ValueError("请先选中一项任务")
        if action=="复制子树":
            self.clip=node
            return path
        if action=="启用全部子任务":
            if node.kind!="group":
                raise ValueError("请选择分组")
            def enable(n):
                return replace(n,enabled=True,children=tuple(enable(c) for c in n.children))
            return self.change("编辑",path,replace(node,children=tuple(enable(c) for c in node.children)))
        if action in ("上移","下移"):
            other=idx+(-1 if action=="上移" else 1)
            if 0<=other<len(siblings):
                siblings[idx],siblings[other]=siblings[other],siblings[idx]
                self.commit(splice(self.items,parent,0,len(siblings),siblings),path)
                return parent+(other,)
            return path
        if action=="移出":
            if not parent:
                return path
            return self.move(path,parent,into=False)
        if action=="启停":
            item=replace(node,enabled=not node.enabled)
        elif action=="复制":
            item=node
            idx+=1
        elif action=="删除":
            item=None
        elif action!="编辑":
            raise ValueError("操作无效")
        self.commit(splice(self.items,parent,idx,0 if action=="复制" else 1,[item] if item else []),path)
        return parent+(idx,) if item else parent

    def inheritance(self,items,path):
        days=set(self.rules.days)
        limits=self.rules
        repeat=1
        for index in path:
            group=items[index]
            limits=group.rules.inherit(limits)
            days.intersection_update(group.rules.days)
            repeat*=group.repeat if group.enabled else 0
            items=group.children
        schedule="".join(sorted(days))
        if not schedule or not repeat:
            return "上级限制，无法执行"
        summary=replace(limits,days=schedule).summary or "使用每日配置"
        return f"{summary} · 上级重复 {repeat} 次"

    def move(self,source,dest,into=True,confirm=None):
        if not source or source==dest:
            return source
        if dest[:len(source)]==source:
            raise ValueError("不能把分组移入自身或子项")
        origin=branch(self.items,source[:-1])[source[-1]]
        items=splice(self.items,source[:-1],source[-1],1)
        k=len(source)-1
        if len(dest)>k and dest[:k]==source[:-1] and dest[k]>source[k]:
            dest=dest[:k]+(dest[k]-1,)+dest[k+1:]
        if not dest or (into and branch(items,dest[:-1])[dest[-1]].kind=="group"):
            parent,index=dest,len(branch(items,dest))
        else:
            parent,index=dest[:-1],dest[-1]+1
        if confirm:
            before=self.inheritance(self.items,source[:-1])
            after=self.inheritance(items,parent)
            if before!=after and not confirm(before,after):
                return source
        self.commit(splice(items,parent,index,0,[origin]),source)
        return parent+(index,)

    def compile(self,start=(),*,trace=None,day=None):
        items=expand(self.db.trees,self.name,start,trace,rules=self.db.rules,day=day)
        records,plan=compile_order(items,self.db.plans)
        return records,plan,items

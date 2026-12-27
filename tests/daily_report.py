"""Build a local-only viewer over existing test logs. No game access."""
from html import escape
from pathlib import Path
import re
from datetime import datetime

BASE=Path(__file__).resolve().parents[1]/"build"/"daily-live"


def render(base=BASE):
    runs=[]
    for folder in sorted(base.iterdir(),reverse=True):
        if not re.fullmatch(r"[0-9]{8}-[0-9]{6}-[0-9]{6}",folder.name) or not (folder/"run.log").is_file():
            continue
        lines=(folder/"run.log").read_text("utf8").splitlines()
        photos=sorted(p for p in folder.glob("*.jpg") if re.fullmatch("[0-9]{3}",p.stem))
        if not photos:
            continue
        events={}
        for i,line in enumerate(lines):
            match=re.search(r"截图 ([0-9]{3}) · ",line)
            if match:
                events[match[1]]=lines[max(0,i-1)][9:]
        items=[]
        for index,p in enumerate(photos):
            when=datetime.fromtimestamp(p.stat().st_mtime).strftime("%H:%M:%S")
            title=events.get(p.stem,"停止画面" if index==len(photos)-1 else "观察画面")
            items.append(f'<button class="frame" data-src="{folder.name}/{p.name}"><time>{when}</time> {escape(title)}</button>')
        name=datetime.strptime(folder.name,"%Y%m%d-%H%M%S-%f").strftime("%m-%d  %H:%M:%S")
        runs.append((name,items,escape(chr(10).join(lines))))
    if not runs:
        return
    choices="".join(f'<option>{name}　·　{len(items)} 张</option>' for name,items,_ in runs)
    sections="".join(f'<section hidden><nav>{"".join(items)}</nav><pre>{log}</pre></section>' for _,items,log in runs)
    template="""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>异环助手 · 每日实测回放</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f5f8;color:#192334;font:15px "Microsoft YaHei UI",sans-serif}
header,footer{display:flex;align-items:center;gap:12px;padding:16px 24px}header{background:#fff;border-bottom:1px solid #dde2e8}
h1{font-size:19px;margin:0 auto 0 0}button,select{font:inherit;background:#fff;border:1px solid #d7dde6;border-radius:6px;padding:8px 14px;cursor:pointer}
main{display:grid;grid-template-columns:minmax(0,1fr) 325px;gap:18px;padding:22px}
article,section{background:#fff;border-radius:10px;overflow:hidden;border:1px solid #dee4ed;align-self:start}
img{display:block;width:100%;aspect-ratio:16/9;object-fit:contain;background:#161c24}
footer{padding:12px}footer span{margin-right:auto}nav{padding:8px;max-height:45vh;overflow:auto}
.frame{width:100%;text-align:left;border:0;font-size:14px;line-height:1.65;margin:2px 0}
button:hover,.active{background:#e4f0fc;color:#005ca8}.active{box-shadow:inset 3px 0 #0067b8}
time{font:13px Consolas;color:#60728a;padding-right:8px}pre{padding:14px;white-space:pre-wrap;max-height:31vh;overflow:auto;background:#f8fafc;margin:0;font:13px/1.8 "Microsoft YaHei UI"}
@media(max-width:900px){main{grid-template-columns:1fr}header{flex-wrap:wrap}}
</style>
<header><h1>异环助手　/　每日实测回放</h1><label>选择运行　<select>@CHOICES@</select></label></header>
<main><article><a target="_blank" rel="noopener"><img alt="本地游戏截图"></a>
<footer><span></span><button id="back">上一张</button><button id="next">下一张</button></footer></article>
@SECTIONS@</main>
<script>
const q=s=>document.querySelector(s), all=document.querySelectorAll('section');
let frames=[],index=0;
function show(n){
 index=Math.max(0,Math.min(frames.length-1,n));
 frames.forEach((b,i)=>b.classList.toggle('active',i===index));
 const f=frames[index];q('img').src=q('a').href=f.dataset.src;
 q('span').textContent=(index+1)+' / '+frames.length+'　'+f.textContent;
 f.scrollIntoView({block:'nearest'});
}
function load(){
 const active=all[q('select').selectedIndex];all.forEach(s=>s.hidden=s!==active);
 frames=Array.from(active.querySelectorAll('button'));
 frames.forEach((f,i)=>f.onclick=()=>show(i));
 const log=active.querySelector('pre');log.scrollTop=log.scrollHeight;show(0);
}
q('select').onchange=load;q('#back').onclick=()=>show(index-1);q('#next').onclick=()=>show(index+1);
document.onkeydown=e=>{if(e.target.tagName==='SELECT')return;if(e.key==='ArrowLeft')show(index-1);if(e.key==='ArrowRight')show(index+1)};load();
</script></html>"""
    (base/"index.html").write_text(template.replace("@CHOICES@",choices).replace("@SECTIONS@",sections),"utf8")
    return len(runs),sum(len(items) for _,items,_ in runs)


if __name__=="__main__":
    print(render())

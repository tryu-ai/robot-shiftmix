"""Render the paired finish from the same frame data used by the viewer."""

from pathlib import Path
import base64
from browser import wait
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
sketch = r"""
zh=>{
 const page=document.createElement("canvas")
 page.width=1200
 page.height=630
 const ctx=page.getContext("2d")
 const bg="#f7f5ee", ink="#123a35", grey="#4b655e", orange="#ed6532", dark="#af4114"
 ctx.fillStyle=bg
 ctx.fillRect(0,0,1200,630)
 function label(s,x,y,size,weight,color,align="left",mono=false){
   ctx.font=weight+" "+size+'px '+(mono?'Menlo, monospace':'"Helvetica Neue","PingFang SC",Arial,sans-serif')
   ctx.fillStyle=color;ctx.textAlign=align
   ctx.fillText(s,x,y)
   return ctx.measureText(s).width
 }
 // The logo follows the same three milled strokes as the viewer.
 ctx.save();ctx.translate(51,43);ctx.rotate(-.23)
 ctx.fillStyle=orange;ctx.fillRect(-16,-14,32,8)
 ctx.fillStyle=ink;ctx.fillRect(-12,-2,24,6);ctx.fillRect(-5,7,10,7)
 ctx.restore()
 label("ShiftMix",81,51,27,780,ink)
 label("PushT    /    #00",1161,49,21,650,grey,"right",true)
 const title=zh?"同样一推，能差多少？":"Same push. Different finish?"
 const width=label(title,33,116,zh?56:52,800,ink)
 if(width>=860)throw Error("heading")
 label(zh?"100 段动作，录完即停。":"100 pushes. Stop at the last target.",1163,112,zh?24:23,600,grey,"right")
 const data=matrix(levels,A,B,3)
 for(let j=0;j<2;j++){
   const id=j?B:A
   const q={...tape,box:[82,158,267]}
   const x=j?608:36,W=556,H=364,y=146
   const tile=document.createElement('canvas');tile.width=tile.height=1112
   const state=drawStage(tile.getContext('2d'),tile.width,q,id,150,true)
   if(state.step!==q.n[id]||state.step!==(j?121:119))throw Error("step")
   ctx.save();ctx.beginPath();ctx.roundRect(x,y,W,H,12);ctx.clip()
   ctx.drawImage(tile,0,(tile.height-2*H)/2,tile.width,2*H,x,y,W,H)
   ctx.fillStyle="#092f2a";ctx.beginPath();ctx.roundRect(x+16,y+16,69,42,7);ctx.fill()
   label(j?"B":"A",x+50,y+47,27,700,bg,"center",true)
   ctx.restore()
   label(zh?(j?"横向挪":"向目标挪"):(j?"Sideways":"Toward the goal"),x+2,554,zh?30:29,720,ink)
   label(j?"+10, +10":"+10, −10",x+2,592,23,600,grey,"left",true)
   const count=data.counts[id]
   const sub=zh?"/ 100 段过线":"/ 100 pass"
   const text=label(sub,x+W,585,24,600,grey,"right")
   label(String(count),x+W-text-13,587,73,780,j?dark:ink,"right")
 }
 return page.toDataURL('image/png').split(',')[1]
}"""


def main():
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="chrome")
        p = br.new_page()
        p.goto((root / "index.html").as_uri())
        wait(p, "document.querySelector('#a-count').textContent==='87'")
        for zh in [False, True]:
            out = root / ("cover-zh.png" if zh else "cover.png")
            out.write_bytes(base64.b64decode(p.evaluate(sketch, zh)))
        br.close()


if __name__ == "__main__":
    main()

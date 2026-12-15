# SPDX-License-Identifier: Apache-2.0
"""Produce two Open Graph cards from the bundled simulator playback."""

from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent.parent
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    for lang in ["zh", ""]:
        page = browser.new_page(viewport={"width": 1200, "height": 630})
        page.context.set_offline(True)
        page.goto((BASE / lang / "index.html").as_uri())
        page.wait_for_function("()=>document.querySelector('video').readyState>=2")
        page.evaluate("""async ()=>{
          const video=document.querySelector('video');
          await new Promise(resolve=>{video.onseeked=resolve;video.currentTime=.64})
          const c=document.createElement("canvas"), g=c.getContext('2d')
          c.width=1200;c.height=630;
          const box=(x,y,w,h,r,color)=>{g.fillStyle=color;g.beginPath();g.roundRect(x,y,w,h,r);g.fill()}
          const words=(s,x,y,size,bold,color,width,face='Arial')=>{
            g.fillStyle=color;g.font=bold+' '+size+'px '+face+', "PingFang SC",sans-serif'
            g.fillText(s,x,y,width)
          }
          const zh=document.documentElement.lang.startsWith('zh')
          const navy='#142832',dark='#0a1a24',lime='#bbf36c',paper='#f6f7f1',teal='#006556'
          box(0,0,1200,630,0,paper)
          box(54,58,34,34,8,navy);g.strokeStyle=lime;g.lineWidth=2.3
          g.beginPath();g.arc(71,75,10,0,2*Math.PI);g.stroke()
          g.beginPath();g.moveTo(71,69);g.lineTo(71,75);g.lineTo(76,78);g.stroke()
          words('ShiftMix   /   Frame Clock',102,85,26,700,navy,415)
          words(zh?'给演示视频':'Put the speed',54,245,73,800,navy,479)
          words(zh?'标上倍速':'on screen.',54,340,73,800,navy,470)
          words(zh?'从原片到带计时条的 MP4':'Render a silent MP4 locally.',55,432,31,600,teal,475)
          words(zh?'本机处理 · 无需上传':'No account or upload.',55,477,31,600,teal,475)
          words('tryu-ai.github.io/robot-shiftmix/minute/'+(zh?'zh/':''),55,569,18,500,'#476067',475,'monospace')
          box(564,54,584,522,24,navy)
          box(594,86,10,10,5,lime);words('MUJOCO   /   SIMULATION',615,98,17,600,'#e4edef',440,'monospace')
          box(590,119,532,388,9,dark)
          g.drawImage(video,600,128,512,370)
          g.fillStyle='white';g.beginPath();g.moveTo(600,529);g.lineTo(615,537);g.lineTo(600,545);g.closePath();g.fill()
          box(634,535,308,4,2,'#4e646f');box(634,535,149,4,2,lime);box(776,530,14,14,7,lime)
          words('0.64 / 1.32 s',961,543,16,500,'#e4edef',150,'monospace')
          document.body.replaceChildren(c)
        }""")
        page.locator("canvas").screenshot(
            path=BASE / ("cover-zh.png" if lang else "cover.png")
        )
        page.close()
    browser.close()

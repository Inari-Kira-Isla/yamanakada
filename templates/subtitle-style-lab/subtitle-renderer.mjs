// Extracted original silent subtitle source; no audio dependency. System fonts only.
const subDef=[["建築紀錄","逐字凸顯","karaoke","serif"],["電影片頭","字距收束","tracking","serif"],["科技介面","逐字打字","type","mono"],["人物對話","文字滑入","slide","sans"],["運動節奏","字塊短彈","bounce","heavy"],["漫畫擬聲","逐詞斜入","comic","heavy"],["教學重點","關鍵詞下線","underline","sans"],["紀行標題","上下遮幕展開","mask","serif"],["極簡字幕","淡色輪廓至實色","outline","sans"],["雙語對白","兩行交錯出場","bilingual","sans"],["新聞資訊","橫向亮條掃入","sweep","mono"],["片尾座標","分行錯拍上升","stack","serif"]];
const clamp=(v,a=0,b=1)=>Math.max(a,Math.min(b,v));
export const subtitles=subDef.map(([name,desc,kind,font],i)=>({id:"TX"+String(i+1).padStart(2,"0"),name,desc,kind,font}));
export const captionCSS=".preview{display:grid;place-items:center;min-height:140px;border-radius:12px;overflow:hidden;padding:15px;text-align:center;background:radial-gradient(ellipse at 65% 20%,#355e70,#111d30 55%,#060b15)}.caption{max-width:100%;line-height:1.3;color:white;font-weight:700;word-break:break-word;text-shadow:0 2px 5px #000}.caption span{display:inline-block;margin:0 .08em}.caption.high{background:#070b11;padding:6px;color:white}.caption.light{color:#fff5c1}";
const original={drawSubtitle(t){let c=this.shadowRoot.querySelector(".caption");if(!c)return;let f=this.font==="auto"?this.current.font:this.font;c.style.fontFamily=({sans:"system-ui,sans-serif",serif:"Georgia,'Songti SC',serif",mono:"ui-monospace,monospace",heavy:"system-ui,sans-serif"})[f];c.style.fontWeight=f==="heavy"?900:700;c.style.fontSize=this.size+"px";c.className="caption "+this.contrast;c.replaceChildren();let words=["光影","重塑","城市","記憶"],kind=this.current.kind,p0=matchMedia("(prefers-reduced-motion: reduce)").matches?1:t;if(kind==="bilingual")words=["城市記憶","CITY MEMORY"];if(kind==="stack")words=["城市","光影","記憶"];if(kind==="type")words=["光","影","重","塑","城","市"];words.forEach((w,i)=>{let n=document.createElement("span"),p=clamp(p0*2.25-i*.15);n.textContent=w;switch(kind){case"karaoke":n.style.color=p0*words.length>=i+.5?"#8bf3d2":"";break;case"tracking":n.style.letterSpacing=(1-p)*.32+"em";n.style.opacity=.3+.7*p;break;case"type":n.style.visibility=p>.18?"visible":"hidden";break;case"slide":n.style.transform="translateY("+((1-p)*30)+"px)";n.style.opacity=p;break;case"bounce":n.style.transform="scale("+(0.5+.5*p+.25*Math.sin(p*Math.PI))+")";n.style.opacity=p;break;case"comic":n.style.transform="translateX("+((1-p)*34)+"px) skewX("+(-18*(1-p))+"deg)";n.style.opacity=p;break;case"underline":n.style.borderBottom=p>.6?"3px solid #8bf3d2":"3px solid transparent";break;case"mask":n.style.clipPath="inset("+((1-p)*50)+"% 0)";break;case"outline":n.style.color=p>.65?"":"transparent";n.style.webkitTextStroke=p>.65?"0":"1px #e6f3ff";break;case"bilingual":n.style.display="block";n.style.fontSize=i?".58em":"1em";n.style.transform="translateY("+((1-p)*(i?18:-18))+"px)";n.style.opacity=p;break;case"sweep":n.style.background="linear-gradient(90deg,#407d91 "+p*100+"%,transparent "+p*100+"%)";break;case"stack":n.style.display="block";n.style.transform="translateY("+((1-p)*25)+"px)";n.style.opacity=p;break;}c.append(n);});}};
export function drawSubtitle(c,id,t,{font="auto",size=34,contrast="normal"}={}){const current=subtitles.find(x=>x.id===id);if(!current)throw new RangeError("Unknown subtitle ID");original.drawSubtitle.call({shadowRoot:{querySelector:()=>c},font,current,size,contrast},clamp(t));}

export const records=[
  {
    "id": "TX01",
    "category": "subtitles",
    "title": "建築紀錄",
    "description": "逐字凸顯",
    "technique": "CSS 字幕排版與即時時間插值",
    "interaction": "播放停止、時間拖曳、字型、字級、對比",
    "tags": [
      "字幕字型",
      "文字動態",
      "影片實用"
    ],
    "copySpec": "{\"id\":\"TX01\",\"name\":\"建築紀錄\",\"desc\":\"逐字凸顯\",\"kind\":\"karaoke\",\"font\":\"serif\",\"durationMs\":4000,\"source\":\"本模組 drawSubtitle，系統字型\"}"
  },
  {
    "id": "TX02",
    "category": "subtitles",
    "title": "電影片頭",
    "description": "字距收束",
    "technique": "CSS 字幕排版與即時時間插值",
    "interaction": "播放停止、時間拖曳、字型、字級、對比",
    "tags": [
      "字幕字型",
      "文字動態",
      "影片實用"
    ],
    "copySpec": "{\"id\":\"TX02\",\"name\":\"電影片頭\",\"desc\":\"字距收束\",\"kind\":\"tracking\",\"font\":\"serif\",\"durationMs\":4000,\"source\":\"本模組 drawSubtitle，系統字型\"}"
  },
  {
    "id": "TX03",
    "category": "subtitles",
    "title": "科技介面",
    "description": "逐字打字",
    "technique": "CSS 字幕排版與即時時間插值",
    "interaction": "播放停止、時間拖曳、字型、字級、對比",
    "tags": [
      "字幕字型",
      "文字動態",
      "影片實用"
    ],
    "copySpec": "{\"id\":\"TX03\",\"name\":\"科技介面\",\"desc\":\"逐字打字\",\"kind\":\"type\",\"font\":\"mono\",\"durationMs\":4000,\"source\":\"本模組 drawSubtitle，系統字型\"}"
  },
  {
    "id": "TX04",
    "category": "subtitles",
    "title": "人物對話",
    "description": "文字滑入",
    "technique": "CSS 字幕排版與即時時間插值",
    "interaction": "播放停止、時間拖曳、字型、字級、對比",
    "tags": [
      "字幕字型",
      "文字動態",
      "影片實用"
    ],
    "copySpec": "{\"id\":\"TX04\",\"name\":\"人物對話\",\"desc\":\"文字滑入\",\"kind\":\"slide\",\"font\":\"sans\",\"durationMs\":4000,\"source\":\"本模組 drawSubtitle，系統字型\"}"
  },
  {
    "id": "TX05",
    "category": "subtitles",
    "title": "運動節奏",
    "description": "字塊短彈",
    "technique": "CSS 字幕排版與即時時間插值",
    "interaction": "播放停止、時間拖曳、字型、字級、對比",
    "tags": [
      "字幕字型",
      "文字動態",
      "影片實用"
    ],
    "copySpec": "{\"id\":\"TX05\",\"name\":\"運動節奏\",\"desc\":\"字塊短彈\",\"kind\":\"bounce\",\"font\":\"heavy\",\"durationMs\":4000,\"source\":\"本模組 drawSubtitle，系統字型\"}"
  },
  {
    "id": "TX06",
    "category": "subtitles",
    "title": "漫畫擬聲",
    "description": "逐詞斜入",
    "technique": "CSS 字幕排版與即時時間插值",
    "interaction": "播放停止、時間拖曳、字型、字級、對比",
    "tags": [
      "字幕字型",
      "文字動態",
      "影片實用"
    ],
    "copySpec": "{\"id\":\"TX06\",\"name\":\"漫畫擬聲\",\"desc\":\"逐詞斜入\",\"kind\":\"comic\",\"font\":\"heavy\",\"durationMs\":4000,\"source\":\"本模組 drawSubtitle，系統字型\"}"
  },
  {
    "id": "TX07",
    "category": "subtitles",
    "title": "教學重點",
    "description": "關鍵詞下線",
    "technique": "CSS 字幕排版與即時時間插值",
    "interaction": "播放停止、時間拖曳、字型、字級、對比",
    "tags": [
      "字幕字型",
      "文字動態",
      "影片實用"
    ],
    "copySpec": "{\"id\":\"TX07\",\"name\":\"教學重點\",\"desc\":\"關鍵詞下線\",\"kind\":\"underline\",\"font\":\"sans\",\"durationMs\":4000,\"source\":\"本模組 drawSubtitle，系統字型\"}"
  },
  {
    "id": "TX08",
    "category": "subtitles",
    "title": "紀行標題",
    "description": "上下遮幕展開",
    "technique": "CSS 字幕排版與即時時間插值",
    "interaction": "播放停止、時間拖曳、字型、字級、對比",
    "tags": [
      "字幕字型",
      "文字動態",
      "影片實用"
    ],
    "copySpec": "{\"id\":\"TX08\",\"name\":\"紀行標題\",\"desc\":\"上下遮幕展開\",\"kind\":\"mask\",\"font\":\"serif\",\"durationMs\":4000,\"source\":\"本模組 drawSubtitle，系統字型\"}"
  },
  {
    "id": "TX09",
    "category": "subtitles",
    "title": "極簡字幕",
    "description": "淡色輪廓至實色",
    "technique": "CSS 字幕排版與即時時間插值",
    "interaction": "播放停止、時間拖曳、字型、字級、對比",
    "tags": [
      "字幕字型",
      "文字動態",
      "影片實用"
    ],
    "copySpec": "{\"id\":\"TX09\",\"name\":\"極簡字幕\",\"desc\":\"淡色輪廓至實色\",\"kind\":\"outline\",\"font\":\"sans\",\"durationMs\":4000,\"source\":\"本模組 drawSubtitle，系統字型\"}"
  },
  {
    "id": "TX10",
    "category": "subtitles",
    "title": "雙語對白",
    "description": "兩行交錯出場",
    "technique": "CSS 字幕排版與即時時間插值",
    "interaction": "播放停止、時間拖曳、字型、字級、對比",
    "tags": [
      "字幕字型",
      "文字動態",
      "影片實用"
    ],
    "copySpec": "{\"id\":\"TX10\",\"name\":\"雙語對白\",\"desc\":\"兩行交錯出場\",\"kind\":\"bilingual\",\"font\":\"sans\",\"durationMs\":4000,\"source\":\"本模組 drawSubtitle，系統字型\"}"
  },
  {
    "id": "TX11",
    "category": "subtitles",
    "title": "新聞資訊",
    "description": "橫向亮條掃入",
    "technique": "CSS 字幕排版與即時時間插值",
    "interaction": "播放停止、時間拖曳、字型、字級、對比",
    "tags": [
      "字幕字型",
      "文字動態",
      "影片實用"
    ],
    "copySpec": "{\"id\":\"TX11\",\"name\":\"新聞資訊\",\"desc\":\"橫向亮條掃入\",\"kind\":\"sweep\",\"font\":\"mono\",\"durationMs\":4000,\"source\":\"本模組 drawSubtitle，系統字型\"}"
  },
  {
    "id": "TX12",
    "category": "subtitles",
    "title": "片尾座標",
    "description": "分行錯拍上升",
    "technique": "CSS 字幕排版與即時時間插值",
    "interaction": "播放停止、時間拖曳、字型、字級、對比",
    "tags": [
      "字幕字型",
      "文字動態",
      "影片實用"
    ],
    "copySpec": "{\"id\":\"TX12\",\"name\":\"片尾座標\",\"desc\":\"分行錯拍上升\",\"kind\":\"stack\",\"font\":\"serif\",\"durationMs\":4000,\"source\":\"本模組 drawSubtitle，系統字型\"}"
  }
];
// Self-contained selected silent renderer, intended for a local DOM.
export function copyCode(id){const current=subtitles.find(x=>x.id===id);if(!current)throw new RangeError("Unknown subtitle ID");return ["const subtitles="+JSON.stringify([current])+";","const clamp="+clamp.toString()+";","const original={"+original.drawSubtitle.toString()+"};",drawSubtitle.toString(),"return drawSubtitle;"].join("\n")}

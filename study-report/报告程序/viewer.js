const $=id=>document.getElementById(id),file=$('file'),out=$('content'),edit=$('edit')
let bundle=JSON.parse($('reports').textContent),db,settings={},active,tab,resolved,config,items,mines,cs,actions=[],query,filters
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;")
const unique=a=>[...new Set(a)],sum=(a,f)=>a.reduce((s,x)=>s+f(x),0)
const rate=(a,b)=>b?(100*a/b).toFixed(1)+'%':'—'
const duration=s=>Math.floor(s/3600)+' 小时 '+Math.floor(s%3600/60)+' 分 '+Math.floor(s%60)+' 秒'
function button(label,fn,on=false){return '<button class="'+(on?'active':'')+'" data-action="'+(actions.push(fn)-1)+'">'+esc(label)+'</button>'}
document.addEventListener('click',e=>{let b=e.target.closest('[data-action]');if(b)actions[b.dataset.action]?.()})
function table(head,rows){return '<div class="scroll"><table><thead><tr>'+head.map(h=>'<th>'+esc(h)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'}
function select(id,values,value,hint){return '<select aria-label="'+esc(hint||id)+'" id="'+id+'">'+values.map(x=>'<option '+(value===x?'selected':'')+'>'+esc(x)+'</option>').join('')+'</select>'}
function grouped(rows,key){
 let map=new Map()
 for(let r of rows){let k=key(r);if(!map.has(k))map.set(k,[]);map.get(k).push(r)}
 return [...map].sort((a,b)=>b[1].length-a[1].length)
}
function classify(note,c){
 let hit=x=>x.tags.some(t=>note.tags.includes(t))
 let works=[...new Map(c.works.filter(hit).map(w=>[JSON.stringify([w.parent,w.name]),w])).values()],primary=c.works.find(w=>w.id===c.primary[note.id])
 if(primary) return [primary.parent,primary.name,'手动指定']
 if(works.some(w=>!w.id.startsWith('auto:')))works=works.filter(w=>!w.id.startsWith('auto:'))
 if(works.length===1)return [works[0].parent,works[0].name,'作品标签']
 if(works.length>1)return [unique(works.map(w=>w.parent)).length===1?works[0].parent:'多来源','多来源','多个作品']
 let types=[...new Map(c.types.filter(hit).map(t=>[t.name,t])).values()]
 if(types.length)return [types.length===1?types[0].name:'多来源',types.length===1?'未标注作品':'多来源','类型标签']
 if(note.hint)return [...note.hint,'推断']
 return ['未分类','未标注作品','无来源']
}
function summary(rows){
 let n=rows.length,k=rows.filter(r=>r.first).length
 return '<div class="row"><strong>'+n+(cs?' 张卡片':' 条笔记')+'</strong>已学 '+k+'　待学 '+(n-k)+'　已学占比 '+rate(k,n)+'<small>作答 '+sum(rows,r=>r.reviews)+' 次　答题 '+duration(sum(rows,r=>r.seconds))+'</small></div>'
}
function frame(doc){
 if(!doc)return
 let f=document.createElement('iframe')
 f.setAttribute('sandbox','allow-scripts');f.title=active+' · '+tab;f.style.height='760px'
 const csp='<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; img-src data:; base-uri \'none\'; form-action \'none\'">'
 const helper='<script>new ResizeObserver(()=>parent.postMessage({size:document.body.offsetHeight+10},"*")).observe(document.body);document.addEventListener("click",e=>{const a=e.target.closest("a");if(a){e.preventDefault();parent.postMessage({link:a.getAttribute("href")},"*")}})<\/script>'
 f.srcdoc='<!doctype html>'+csp+doc.replace(/<!doctype html>/i,'').replace('</body>',()=>helper+'</body>')
 $('charts').append(f)
}
window.addEventListener('message',e=>{
 let f=[...document.querySelectorAll('iframe')].find(x=>x.contentWindow===e.source)
 if(!f)return
 if(Number.isFinite(e.data?.size))f.style.height=Math.min(100000,Math.max(120,e.data.size))+'px'
 if(e.data?.link==='https://github.com/L-M-Sherlock/japanese-mining-report')window.open(e.data.link,'_blank','noopener')
 if(!bundle.version&&e.data?.link==='lapis_source_report.html')show('挖词来源')
 if(!bundle.version&&e.data?.link==='lapis_mining_timeline_report.html')show('挖词时间线')
})
const iso=ms=>new Date(ms).toISOString().slice(0,10),day=86400000
function trend(rows,field,title,key,series){
 const pending=field==='pending',newly=field==='first'
 if(!series)rows=rows.filter(r=>r[field])
 if(!rows.length)return
 const groups=grouped(rows,key), labels=series||groups.map(([label])=>label)
 if(labels.length>5)labels.splice(4,Infinity,'其余分类')
 let keys=[...'ajnrb'].slice(0,labels.length),end=Date.parse(bundle.today),start=rows.reduce((m,r)=>Math.min(m,Date.parse(series?r.day:r[field])),end)
 if(!Number.isFinite(start)||end-start>day*50000)return
 let point=()=>Object.fromEntries(keys.map(k=>[k,0])),total=point(),weeks=[],cum=[{d:iso(start-day),...total}]
 const days=new Map(grouped(rows,r=>r.day))
 const learned=new Map(grouped(rows.filter(r=>r.first),r=>series&&r.first<r.day?r.day:r.first))
 const bucket=r=>keys[labels.indexOf(key(r))]||keys.at(-1)
 for(let t=start,i=0;t<=end;t+=day,i++){
   let d=iso(t)
   if(i%7===0)weeks.push({d,days:0,...point()})
   let w=weeks.at(-1);w.end=d;w.days++
   for(let r of (newly?learned:days).get(d)||[]){
     const k=bucket(r);total[k]++;if(!pending)w[k]++
   }
   if(pending){
     for(let r of learned.get(d)||[])total[bucket(r)]--
     for(let k of keys)w[k]+=total[k]
   }
   cum.push({d,...total})
 }
 for(let w of weeks)for(let k of keys)w[k]/=w.days
 if(weeks.length===1)weeks.push({...weeks[0],d:iso(start+day)})
 let h=bundle.template.replace(/<header[\s\S]*?<\/header>/,()=>'<header class="jp-study-header"><h2>'+esc(title)+'</h2><div class="text-small text-muted">'+iso(start)+'—'+bundle.today+' · 按 Anki '+bundle.roll+' 时换日 · 每周日均含未学习的日期</div><div class="jp-study-summary">'+keys.map((k,i)=>'<span>'+esc(labels[i])+' <strong>'+total[k]+' '+(cs?'张':'条')+'</strong></span>').join('')+'</div></header>')
 .replace('const weeklyInput = [];','const weeklyInput = '+JSON.stringify(weeks)+';')
 .replace('const cumulativeInput = [];','const cumulativeInput = '+JSON.stringify(cum)+';')
 .replace(/const order = .*?;/,'const order = '+JSON.stringify(keys)+';')
 .replace(/.*data-series="([ajnrb])".*/g,(s,k)=>keys.includes(k)?s:'')
 .replace(/每周日均挖词/g,pending?'每周日均待学存量':'每周日均挖词').replace(/累计挖词/g,pending?'每日末待学存量':'累计挖词')
 .replace(/挖词/g,field==='first'?(cs?'新学卡片数':'新学笔记数'):cs?'制卡数':'挖词')
 .replace(/SERIES(\d)/g,(_,i)=>esc(labels[i]||'').replaceAll('\\','&#92;').replace(/[\r\n]/g,' '))
 h=h.replace(/截至 [0-9-]+ 累计 0(?:[.]0)? 条/,'截至 '+bundle.today+(pending?' 待学 ':' 累计 ')+sum(keys,k=>total[k])+' 条')
 if(pending)h=h.replace("yTitle: '累计条'","yTitle: '待学条数'").replaceAll("'条 / 天'","'条'")
 if(cs)h=h.replaceAll('条','张')
 if(cum.length<150)h=h.replace('width < 480 ? d3.timeMonth.every(4) : d3.timeMonth.every(2)','width < 480 ? 4 : 8').replace("d3.timeFormat('%Y-%m')","d3.timeFormat('%m-%d')")
 frame(h.replace('</head>',()=>'<script>'+bundle.d3+'<\/script></head>'))
}
function show(name,section='概览'){
 active=name;tab=section;cs=name==='计算机';filters={view:'按载体',metric:'挖词',pins:[],limit:'5',type:'全部类型',work:'全部作品',period:'日',text:''};query={mode:'AND',tags:[],exclude:[]}
 draw();scrollTo(0,0)
}
function draw(){
 actions=[];out.innerHTML='';$('charts').replaceChildren();$('welcome').hidden=!!active
 let names=Object.keys(bundle.pages)
 $('bar').innerHTML=names.filter(n=>!n.includes(' / ')).map(n=>button(n,()=>show(n),active?.split(' / ')[0]===n)).join('')+'<small>'+esc(bundle.date||'')+'</small><button id="load" onclick="file.click()">载入报告</button>'
 $('sub').innerHTML=''
 if(!active)return
 if(bundle.version!==4){
   $('sub').innerHTML=names.filter(n=>n.startsWith(active.split(' / ')[0]+' / ')).map(n=>button(n.split(' / ')[1],()=>show(n),n===active)).join('')
   out.innerHTML='<small>旧版快照，分类沿用生成时的结果。请用新版更新器重新生成。</small>';return frame(bundle.pages[active])
 }
 if(!['英语','日语','计算机'].includes(active))return frame(bundle.pages[active])
 config=settings[active]??={types:[],works:[],primary:{},queries:[]}
 items=bundle.data[active];mines=items.filter(r=>r.kind==='自主挖词')
 resolved=detect(mines,config)
 for(let r of mines)[r.type,r.work,r.rule]=classify(r,resolved)
 let tabs=cs?['概览','制卡统计','知识点分析']:['概览','挖词分析','挖词时间线','设置']
 $('sub').innerHTML=tabs.map(t=>button(t,()=>show(active,t),t===tab)).join('')
 if(tab==='概览'){
   frame(bundle.pages[active])
   if(cs)return
   let div=document.createElement('section');div.innerHTML='<h2>'+active+'挖词</h2>'+(mines.length?summary(mines):'<p>暂无自主挖词。预制词库只参与学习统计。</p>')
   $('charts').append(div)
   trend(mines,'day',active+'挖词趋势',r=>r.type)
   if(bundle.extra[active])frame(bundle.extra[active])
   else $('charts').insertAdjacentHTML('beforeend','<section>尚无有效作答记录。</section>')
 }else if(tab==='制卡统计'){
   out.innerHTML=summary(items);frame(bundle.extra[active])
 }else if(tab==='挖词时间线')timeline()
 else if(tab==='挖词分析')mining()
 else if(tab==='设置')preferences()
 else analysis()
}
function breakdown(rows,key,heading,open){
 // Round at cumulative boundaries so displayed percentages add up to 100.
 let seen=0
 return table([heading,'数量','占比','已学','待学','作答次数','答题时长'],grouped(rows,key).map(([k,a])=>{
   let n=a.filter(r=>r.first).length,prev=Math.round(1000*seen/rows.length);seen+=a.length
   return [open?button(k,()=>open(k)):esc(k),a.length,'<span class="track"><i style="width:'+100*a.length/rows.length+'%"></i></span>'+((Math.round(1000*seen/rows.length)-prev)/10).toFixed(1)+'%',n,a.length-n,sum(a,r=>r.reviews),duration(sum(a,r=>r.seconds))]
 }))
}
function detail(rows){
 return table(['挖词日','笔记 ID','材料 / 作品','依据','新学日','主来源'],rows.map(r=>[r.day,esc(r.id),esc(r.type+' / '+r.work),esc(r.rule),r.first||'待学',button(config.primary[r.id]?'修改':'指定',()=>primary(r))]))
}
function detect(rows,c){
 const ignored=c.ignored??['yomitan','lang','语言','英语','日语']
 const tags=unique(rows.flatMap(r=>r.tags)).filter(t=>!ignored.some(i=>t===i||t.startsWith(i+'::')))
 const roots=new Set(['动漫','动画','小说','游戏','电影','网络文章','书籍','漫画','电视剧','视频','文章','播客',...tags.filter(t=>t.includes('::')).map(t=>t.split('::')[0])])
 const aliases=new Map(c.types.flatMap(t=>t.tags.map(x=>[x,t.name])))
 const linked=new Set(c.works.flatMap(w=>w.tags))
 const found=new Map()
 for(let tag of tags){
   let [root,name]=tag.split('::')
   if(!name||linked.has(tag))continue
   let parent=aliases.get(root)||root,id='auto:'+JSON.stringify([parent,name])
   if(!found.has(id))found.set(id,{id,parent,name,tags:[]})
   found.get(id).tags.push(tag)
 }
 return {...c,types:[...c.types,...tags.filter(t=>roots.has(t)&&!aliases.has(t)).map(name=>({name,tags:[name]}))],
 works:[...c.works,...found.values()]}
}
function refine(){
 let tags=unique(mines.flatMap(r=>[...r.tags.flatMap(ancestors),'类型 · '+r.type,'作品 · '+r.work])).sort()
 modal('筛选自挖笔记',select('logic',['AND','OR'],query.mode,'匹配方式')+'　全部命中 / 任一命中<div id="yesTags"></div><details><summary>排除标签</summary><div id="noTags"></div></details><input id="queryName" placeholder="填写名称可保存筛选"><div id="saved"></div>',()=>{
    query={mode:$('logic').value,tags:yes(),exclude:no()}
    const name=$('queryName').value.trim()
    if(name)config.queries=[...config.queries.filter(q=>q.name!==name),{...query,name}]
    filters.pins=[]
 })
 const yes=picker('yesTags',tags,query.tags),no=picker('noTags',tags,query.exclude)
 function saved(){
   $('saved').replaceChildren()
   for(let q of config.queries){
     for(let [text,fn] of [[q.name,()=>{query=q;filters.pins=[];edit.close();draw()}],[' × ',()=>{config.queries=config.queries.filter(x=>x!==q);put('rules-v4',settings);saved()}]]){
       let b=document.createElement('button');b.type='button';b.textContent=text;b.onclick=fn;$('saved').append(b)
     }
   }
 }
 saved()
}
function mining(){
 if(!mines.length){out.innerHTML='<h2>'+active+'挖词分析</h2><p>暂无自主挖词。预制词库只参与学习统计。</p>';return}
 const base=mines.filter(r=>matches(r,query))
 const clear=()=>{query={mode:'AND',tags:[],exclude:[]};filters.pins=[];draw()}
 if(!base.length){out.innerHTML='未匹配到笔记　'+button('清空筛选',clear);return}
 const f=filters,types=grouped(base,r=>r.type).map(x=>x[0])
 if(!types.includes(f.medium))f.medium=types[0]
 const byType=f.view==='按载体',within=f.view==='按作品'
 const rows=within?base.filter(r=>r.type===f.medium):base
 const key=r=>byType?r.type:r.work
 const names=grouped(rows,key).map(x=>x[0])
 const chosen=f.pins.filter(n=>names.includes(n))
 const order=unique([...chosen,...names])
 const limit=Number(f.limit),visible=order.slice(0,order.length>limit?Math.min(4,limit):limit)
 const rest=byType?'其余载体':'其余作品'
 const labels=visible.length===order.length?visible:[...visible,rest]
 const field={'挖词':'day','新学':'first','待学存量':'pending'}[f.metric]
 const header=within?f.medium+' · 作品':byType?'载体':'全部作品'
 out.innerHTML='<div class="row">'+['按载体','按作品','全部作品'].map(v=>button(v,()=>{f.view=v;f.pins=[];draw()},f.view===v)).join('')+
 (within?select('medium',types,f.medium,'载体'):'')+button('高级筛选',refine)+(query.tags.length||query.exclude.length?button('清空筛选',clear):'')+'</div><div class="row">'+
 ['挖词','新学','待学存量'].map(m=>button(m,()=>{f.metric=m;draw()},f.metric===m)).join('')+
 '<small>单列前</small>'+select('limit',['1','2','3','4','5'],f.limit,'单列数量')+
 button('选择'+(byType?'载体':'作品')+(chosen.length?' ('+chosen.length+')':''),()=>{
   modal('优先展示','<p>勾选要单列的项目，剩余位置按挖词数补齐。超过五项时留一色汇总其余项目。</p><div id="pickSeries"></div>',()=>{
     const picks=read()
     if(picks.length>(names.length>5?4:5)){alert('请减少勾选，原图最多显示五种颜色。');return false}
     f.pins=picks;f.limit=String(Math.max(limit,picks.length))
   })
   const read=picker('pickSeries',names,chosen)
 })+'</div><small>'+({day:'按笔记创建日统计，每条自主挖词只计一次。',first:'按自挖笔记首次有效作答日统计，预制词库不计入。',pending:'每日结束时仍未首次作答的自挖笔记数。上图取每周日均，下图展示每日余额。'})[field]+'</small>'
 if(within)$('medium').onchange=()=>{f.medium=$('medium').value;f.pins=[];draw()}
 $('limit').onchange=()=>{f.limit=$('limit').value;f.pins=f.pins.slice(0,+f.limit);draw()}
 trend(rows,field,header+' · '+f.metric+'趋势',r=>visible.includes(key(r))?key(r):rest,labels)
 let div=document.createElement('section')
 div.innerHTML='<h2>'+esc(header)+'分布</h2>'+summary(rows)+breakdown(rows,key,byType?'载体':'作品',name=>{
    if(byType){f.view='按作品';f.medium=name;f.pins=[]}
    else {f.pins=[name]}
    draw();scrollTo(0,0)
 })+'<small>数量与占比按全部自挖笔记计算。点击'+(byType?'载体查看其中的作品。':'作品在上图中优先展示。')+'</small>'
 $('charts').append(div)
}
function preferences(){
 out.innerHTML='<h2>标签识别</h2><p>自动读取「载体::作品」。只标载体的笔记归入未标注作品。下方可合并别名或修正分类。</p>'+
 '<div class="row">'+button('忽略标签',()=>{
   modal('忽略标签','<p>勾选的标签和子标签不参与自动识别。手动规则优先。</p><div id="ignored"></div>',()=>{config.ignored=read()})
   const read=picker('ignored',unique(mines.flatMap(r=>r.tags.flatMap(ancestors))).sort(),config.ignored??['yomitan','lang','语言','英语','日语'])
 })+button('导出全部规则',exportRules)+button('导入规则',()=>$('import').click())+'<input hidden type="file" accept=".json" id="import"></div>'+management()+
 '<h3>修正来源</h3><input id="findNote" type="search" placeholder="作品、标签或笔记 ID"><div id="fix"></div>'
 $('import').onchange=importRules
 const offset=actions.length
 function refresh(){
   actions.length=offset
   let q=$('findNote').value.trim().toLowerCase()
   $('fix').innerHTML=detail(mines.filter(r=>[r.id,r.type,r.work,...r.tags].join(' ').toLowerCase().includes(q)).sort((a,b)=>Number(b.work==='多来源')-Number(a.work==='多来源')))
 }
 $('findNote').oninput=refresh;refresh()
}
function timeline(){
 let options=unique(mines.filter(r=>filters.type==='全部类型'||r.type===filters.type).map(r=>r.work))
 out.innerHTML='<h2>'+active+'挖词时间线</h2><div class="row">'+select('period',['日','周','月'],filters.period,'时间粒度')+select('type',['全部类型',...unique(mines.map(r=>r.type))],filters.type,'类型')+select('work',['全部作品',...options],filters.work,'作品')+'<input type="search" id="text" placeholder="作品、标签或笔记 ID" value="'+esc(filters.text)+'"></div><div id="results"></div>'
 for(let k of ['period','type','work'])$(k).onchange=()=>{filters[k]=$(k).value;if(k==='type')filters.work='全部作品';draw()}
 const offset=actions.length
 function refresh(){
   actions.length=offset
   let rows=mines.filter(r=>(filters.type==='全部类型'||r.type===filters.type)&&(filters.work==='全部作品'||r.work===filters.work)&&[r.id,r.work,r.type,...r.tags].join(' ').toLowerCase().includes(filters.text.toLowerCase())).sort((a,b)=>b.id-a.id)
   function period({day:d}){return filters.period==='日'?d:filters.period==='月'?d.slice(0,7):iso(Date.parse(d)-((new Date(d).getUTCDay()+6)%7)*day)+' 起'}
   $('results').innerHTML=summary(rows)+grouped(rows,period).sort(([a],[b])=>b.localeCompare(a)).map(([k,a],i)=>'<details '+(i===0?'open':'')+'><summary class="row">'+k+'　'+a.length+' 条　<small>'+esc(unique(a.map(r=>r.work)).join('、'))+'</small></summary>'+detail(a)+'</details>').join('')
 }
 $('text').oninput=()=>{filters.text=$('text').value;refresh()};refresh()
}
function modal(title,body,accept){
 edit.innerHTML='<form><h2>'+esc(title)+'</h2>'+body+'<div class="row"><button type="submit" class="pill">保存</button><button type="button" id="cancel">取消</button></div></form>'
 $('cancel').onclick=()=>edit.close()
 edit.querySelector('form').onsubmit=e=>{e.preventDefault();if(accept()!==false){edit.close();save()}}
 edit.showModal()
}
function primary(r){
 if(!resolved.works.length){alert('请先到「设置」添加材料类型和作品。');return}
 modal('指定主来源 · '+r.id,select('chosen',['自动判断',...resolved.works.map(w=>w.parent+' / '+w.name)],'自动判断','主来源'),()=>{
   let w=resolved.works[$('chosen').selectedIndex-1]
   if(w)config.primary[r.id]=w.id
   else delete config.primary[r.id]
 })
 $('chosen').selectedIndex=resolved.works.findIndex(w=>w.id===config.primary[r.id])+1
}
function ancestors(t){return t.split('::').map((_,i)=>t.split('::').slice(0,i+1).join('::'))}
function picker(id,tags,selected){
 let box=$(id)
 box.innerHTML='<input type="search" placeholder="搜索标签" aria-label="搜索标签"><div class="tags">'+unique([...selected,...tags]).map(t=>'<label><input type="checkbox" value="'+esc(t)+'" '+(selected.includes(t)?'checked':'')+'>'+esc(t)+'</label>').join('')+'</div>'
 let input=box.querySelector('input')
 input.oninput=()=>box.querySelectorAll('label').forEach(l=>l.hidden=!l.textContent.toLowerCase().includes(input.value.toLowerCase()))
 return ()=>Array.from(box.querySelectorAll(':checked'),n=>n.value)
}
function rule(work,item,parent){
 let list=work?config.works:config.types
 if(work&&!config.types.length){alert('请先添加材料类型。');return}
 modal((item?'编辑':'添加')+(work?'作品':'材料类型'),(work?select('parent',config.types.map(t=>t.name),item?.parent||parent,'所属类型'):'')+'<label>名称　<input id="name" required maxlength="80" value="'+esc(item?.name||'')+'" placeholder="'+(work?'示例作品':'动画')+'"></label><p>勾选任一标签即可匹配，也可填写别名标签。留空可用于手动归类。</p><div id="choose"></div><input id="aliases" placeholder="额外标签，用空格分隔">',()=>{
   let name=$('name').value.trim()
   if(!name||['多来源','未分类','全部作品','全部类型','其余分类'].includes(name)||list.some(x=>x!==item&&x.name===name)){alert('请使用唯一且非保留的名称。');return false}
   let tags=unique([...chosen(),...$('aliases').value.split(/\s+/).filter(Boolean)])
   if(!work&&item)for(let w of config.works)if(w.parent===item.name)w.parent=name
   let entry=item||{id:globalThis.crypto.randomUUID()}
   Object.assign(entry,{name,tags});if(work)entry.parent=$('parent').value
   if(!item)list.push(entry)
 })
 let chosen=picker('choose',unique(mines.flatMap(r=>r.tags)).sort(),item?.tags||[])
}
function removeRule(x,work){
 if(!work&&config.works.some(w=>w.parent===x.name)){alert('请先移动或删除该类型下的作品。');return}
 if(!confirm('删除「'+x.name+'」的映射？关联记录将重新自动归类。'))return
 if(work){config.works=config.works.filter(w=>w!==x);for(let id in config.primary)if(config.primary[id]===x.id)delete config.primary[id]}
 else config.types=config.types.filter(t=>t!==x)
 save()
}
function management(){
 let rows=[]
 function row(x,work){return [(work?'　↳ ':'')+esc(x.name),esc(x.tags.join('、')||'—'),work?'':button('添加作品',()=>rule(true,null,x.name)),button('编辑',()=>rule(work,x)),button('删除',()=>removeRule(x,work))]}
 for(let t of config.types){rows.push(row(t,false));for(let w of config.works.filter(w=>w.parent===t.name))rows.push(row(w,true))}
 return '<div class="row"><h2>材料与作品</h2>'+button('＋ 添加类型',()=>rule(false))+'</div><p>手动规则仅用于例外。添加类型后可添加作品，勾选多个标签即可合并别名。</p>'+(rows.length?table(['类型 / 作品','匹配标签','','',''],rows):'')
}
function matches(r,q){
 let tags=new Set(r.tags.flatMap(ancestors))
 if(r.type)tags.add('类型 · '+r.type)
 if(r.work)tags.add('作品 · '+r.work)
 return !q.exclude.some(t=>tags.has(t))&&(!q.tags.length||(q.mode==='AND'?q.tags.every(t=>tags.has(t)):q.tags.some(t=>tags.has(t))))
}
function analysis(){
 let base=cs?items:mines
 let focus=cs?bundle.focusTotals||{}:{}
 let tags=unique(base.flatMap(r=>r.tags.flatMap(ancestors))).sort()
 out.innerHTML=(cs?'<h2>计算机知识点分析</h2><p>按卡片计数，父标签包含所有子标签。答题时长单列，不推算专注时间。</p>':management())+
 '<div class="row">'+button('导出全部规则',exportRules)+button('导入规则',()=>$('import').click())+'<input hidden type="file" accept=".json" id="import"><small>仅保存在此浏览器，导出后可迁移。</small></div><h3>标签筛选'+(cs?'':' · 仅自主挖词')+'</h3><div class="row">'+select('mode',['AND','OR'],query.mode,'组合方式')+'<small>AND 全部命中　OR 任一命中</small></div><div id="include"></div><details '+(query.exclude.length?'open':'')+'><summary>NOT 排除标签</summary><div id="exclude"></div></details>'+(cs?'<details '+(query.focus?.length?'open':'')+'><summary>关联专注标签</summary><small>只合计勾选的专注记录，可随筛选保存。</small><div id="focusTags"></div></details>':'')+'<div class="row"><button class="pill" id="apply">分析</button>'+button('清空',()=>show(active,tab))+button('保存筛选',()=>{let name=prompt('筛选名称')?.trim();if(name){read();config.queries=config.queries.filter(q=>q.name!==name);config.queries.push({...query,name});save()}})+'</div>'+
 config.queries.map(q=>button(q.name,()=>{query=q;draw()})+button('×',()=>{config.queries=config.queries.filter(x=>x!==q);save()})).join(' ')+'<div id="result"></div>'
 let include=picker('include',tags,query.tags),exclude=picker('exclude',tags,query.exclude)
 let chosenFocus=cs?picker('focusTags',Object.keys(focus),query.focus||[]):()=>[]
 function read(){query={mode:$('mode').value,tags:include(),exclude:exclude(),focus:chosenFocus()}}
 $('apply').onclick=()=>{read();draw()}
 $('import').onchange=importRules
 let rows=base.filter(r=>matches(r,query))
 $('result').innerHTML=(cs&&query.focus?.length?'<p>关联专注 '+duration(sum(query.focus,t=>Number(focus[t])||0))+' · '+esc(query.focus.join('、'))+'</p>':'')+summary(rows)+(cs?breakdown(rows,r=>r.deck,'牌组'):detail(rows))
 trend(rows,'day',cs?'制卡趋势':'挖词趋势',r=>cs?r.deck:r.type)
 trend(rows,'first',cs?'新学卡片趋势':'新学笔记趋势',r=>cs?r.deck:r.type)
}
function exportRules(){
 let a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([JSON.stringify({version:1,settings},null,2)],{type:'application/json'}))
 a.download='学习报告-标签规则.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
function valid(s){
 const strings=a=>Array.isArray(a)&&a.every(t=>typeof t==='string')
 return s&&Object.keys(s).every(k=>{
   let c=s[k]
   return ['英语','日语','计算机'].includes(k)&&[c.types,c.works,c.queries].every(list=>Array.isArray(list)&&list.every(x=>typeof x.name==='string'&&strings(x.tags)))&&c.works.every(w=>typeof w.id==='string'&&c.types.some(t=>t.name===w.parent))&&c.queries.every(q=>strings(q.exclude)&&(!q.focus||strings(q.focus))&&['OR','AND'].includes(q.mode))&&(!c.ignored||strings(c.ignored))&&c.primary&&Object.keys(c.primary).every(k=>/^\d+$/.test(k)&&(c.works.some(w=>w.id===c.primary[k])||String(c.primary[k]).startsWith('auto:')))
 })
}
async function importRules(e){
 try{
   let obj=JSON.parse(await e.target.files[0].text())
   if(obj.version!==1||!valid(obj.settings))throw Error()
   if(confirm('用文件替换本浏览器的全部标签规则、主来源和筛选？')){settings=obj.settings;save()}
 }catch{alert('标签规则文件格式无效。')}
}
function put(key,value){
 if(!db)return unavailable()
 try{
   let tx=db.transaction('report','readwrite')
   tx.onabort=unavailable;tx.objectStore('report').put(value,key)
 }catch{unavailable()}
}
function unavailable(){$('warn').textContent='浏览器无法持久保存设置，请导出规则备份。'}
function save(){put('rules-v4',settings);draw()}
function display(value){
 if(!Object.keys(value.pages).length||Object.values(value.pages).some(v=>typeof v!=='string'))throw Error()
 if(value.version===4){
  const date=s=>typeof s==='string'&&/^\d{4}-\d\d-\d\d$/.test(s)
  if(!date(value.today)||!Number.isInteger(value.roll)||!['英语','日语','计算机'].every(k=>Array.isArray(value.data[k])&&value.data[k].every(r=>Number.isSafeInteger(r.id)&&date(r.day)&&(!r.first||date(r.first))&&Array.isArray(r.tags)&&r.tags.every(t=>typeof t==='string')&&Number.isFinite(r.reviews)&&Number.isFinite(r.seconds))))throw Error()
 }
 bundle=value;show(Object.keys(value.pages)[0])
}
async function openFile(f){
 if(!f)return
 try{
  let m=(await f.text()).match(/<script type="application\/json" id="reports">([\s\S]*?)<\/script>/)
  let value=JSON.parse(m[1]);display(value);put('last',value)
 }catch{alert('请选择本地更新器生成的学习报告 HTML。')}finally{file.value=''}
}
file.onchange=()=>openFile(file.files[0]);document.ondragover=e=>e.preventDefault();document.ondrop=e=>{e.preventDefault();openFile(e.dataTransfer.files[0])}
function init(){
 if(Object.keys(bundle.pages).length)display(bundle)
 else{
  show('')
  if(db){let q=db.transaction('report').objectStore('report').get('last');q.onsuccess=()=>{if(q.result&&!active)display(q.result)}}
 }
}
try{
 const req=indexedDB.open('anki-viewer',1)
 req.onupgradeneeded=()=>req.result.createObjectStore('report')
 req.onerror=()=>{unavailable();init()}
 req.onsuccess=()=>{
   db=req.result
   let q=db.transaction('report').objectStore('report').get('rules-v4')
   q.onsuccess=()=>{if(valid(q.result))settings=q.result;init()}
   q.onerror=()=>{unavailable();init()}
 }
}catch{unavailable();init()}

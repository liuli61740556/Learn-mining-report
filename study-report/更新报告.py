#!/usr/bin/env python3
"""Jarrett Ye japanese-mining-report 026401e 的本地数据适配器。"""
from pathlib import Path
from collections import defaultdict, Counter
from datetime import datetime,timedelta
from contextlib import closing
from zoneinfo import ZoneInfo
import sqlite3,os,sys,re,json,html,time,webbrowser,tempfile
ROOT=Path(__file__).resolve().parent
WORK=ROOT/'报告程序'
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT.parent))
sys.path.insert(0,str(WORK))
import focus
from scripts.generate_learning_time_data import render_trend_html,summarize_daily
from scripts.visualize_lapis_sources import load_records
DB=Path(os.environ.get('ANKI_DB',Path.home()/'.local/share/Anki2/User 1/collection.anki2')).expanduser().resolve()
REPORT=ROOT/'学习报告.html'
TZ=ZoneInfo('Asia/Shanghai')
D3=(WORK/'d3.js').read_text()
SHELL=(WORK/'viewer.html').read_text().replace('/*VIEWER*/',(WORK/'viewer.js').read_text())
KEYS='ajnrb'
def classify(deck,tags,rules):
    matches=[k for k in rules['牌组'] if deck==k or deck.startswith(k+'::')]
    domain,kind=rules['牌组'][max(matches,key=len)] if matches else ('其他学科','卡片')
    languages=[lang for lang,labels in rules['语言标签'].items() if set(tags).intersection(labels)]
    if len(languages)>1:return '其他学科','待分类'
    if languages:
        domain=languages[0]
        if kind=='卡片':kind='待分类'
    elif not matches and any(t.split('::')[0]=='计算机' for t in tags):
        domain='计算机'
    return ('其他学科' if domain=='待分类' else domain),kind

def chart(title,events,labels,start,end,kind,subtitle,seq):
    length=(end-start).days+1
    days=[start+timedelta(days=i) for i in range(length)]
    counts=defaultdict(Counter)
    for day,name,v in events:counts[day][name]+=v
    is_time=kind=='学习时间'
    unit='分钟' if is_time else ('条' if '挖词' in kind or (title in focus.LANGS and kind=='新学笔记数') else '张')
    daily=[{'d':str(d),**{k:counts[d][labels[j]] if j<len(labels) else 0 for j,k in enumerate(KEYS)}} for d in days]
    payload=summarize_daily(daily)
    if not is_time:
        # Restore counts after the upstream conversion from seconds to minutes and hours.
        for point in payload['cumulativeHours']:
            for k in KEYS:point[k]=round(point[k]*3600)
        for point in payload['weeklyMinutesPerDay']:
            for k in KEYS:point[k]*=60
        payload['totalsHours']=payload['totalsSeconds']
        payload['totalHours']=sum(payload['totalsSeconds'].values())
        payload['meanMinutesPerDay']*=60
        payload['recent28Days']['meanMinutesPerDay']*=60
        payload['peakWeek']['totalMinutesPerDay']*=60
    week=payload['weeklyMinutesPerDay']
    avg=payload['meanMinutesPerDay'];recent=payload['recent28Days']['meanMinutesPerDay'];peak=payload['peakWeek']['totalMinutesPerDay']
    payload.update(start=str(start),end=str(end),dayCount=length)
    doc=render_trend_html(payload)
    doc=re.sub(r'    <div class="text-small text-muted">TV/OVA.*?重复累计</div>',lambda m:'    <div class="text-small text-muted">'+html.escape(subtitle)+'</div>',doc,flags=re.S)
    doc=doc.replace('开始学日语以来的学习时间趋势',title+kind+'趋势')
    doc=re.sub(r'<desc[^>]*>.*?</desc>','',doc)
    doc=doc.replace("const order = ['a', 'j', 'n', 'r', 'b'];",'const order = '+json.dumps(list(KEYS[:len(labels)]))+';')
    for j,old in enumerate(['背单词','看番（日语字幕）','看番（无字幕）','读轻小说','听有声书']):
        oldsum=['背单词','日语字幕看番','无字幕看番','读轻小说','听有声书'][j]
        if j>=len(labels):
            doc=re.sub(r'^.*(?:data-series="'+KEYS[j]+r'"|<span>'+oldsum+r'累计).*?\n','',doc,flags=re.M)
            continue
        safe=html.escape(labels[j]).replace(chr(92),'&#92;').replace(chr(10),' ').replace(chr(13),' ')
        if is_time:
            secs=payload['totalsSeconds'][KEYS[j]]
            pct=100*secs/(sum(payload['totalsSeconds'].values()) or 1)
            display=focus.fmt(round(secs))
            doc=re.sub(re.escape(oldsum)+r'累计 <strong>[^<]+',oldsum+f'累计 <strong>{display} · {pct:.1f}%',doc)
        doc=doc.replace(oldsum+'累计',safe+'累计').replace(old,safe)
    if length<150:
        doc=doc.replace('width < 480 ? d3.timeMonth.every(4) : d3.timeMonth.every(2)','width < 480 ? 4 : 8').replace("d3.timeFormat('%Y-%m')","d3.timeFormat('%m-%d')")
    if len(week)==1:
        doc=doc.replace('const weeklyData = weeklyInput.map',"""weeklyInput.push({...weeklyInput[0],d:d3.timeFormat('%Y-%m-%d')(d3.timeDay.offset(parseDate(weeklyInput[0].d),1))});
    const weeklyData = weeklyInput.map""")
    for key,val in [('全期日均',avg),('最近 4 周',recent),('峰值周',peak)]:
        doc=re.sub(key+r' <strong>\d+ 分钟',f'{key} <strong>{val:.1f} 分钟',doc)
    if not is_time:
        doc=doc.replace('学习时间',kind).replace('每周日均时间','每周日均'+kind).replace('分钟',unit).replace('小时',unit).replace("'分'","'"+unit+"'").replace("'分 / 天'","'"+unit+" / 天'").replace('endTotal.toFixed(1)','endTotal.toFixed(0)')
        doc=re.sub(r'(\d+)\.0 '+unit+r'</(strong|span)>',r'\1 '+unit+r'</\2>',doc)
    doc=doc.replace('每周日均张（','每周日均张数（').replace('每周日均条（','每周日均条数（')
    doc=re.sub('每周日均(条|张)(?!数)',r'每周日均\1数',doc)
    return doc.replace('jp-study-all-time-trend','jp-study-all-time-trend-'+str(seq))

def trend(title,rows,today,roll,state=None,*,separate=False):
    def day(ms):return (datetime.fromtimestamp(ms/1000,TZ)-timedelta(hours=roll)).date()
    lang=title in focus.LANGS
    added={};first={};reviews=[];unique=set();auto=Counter()
    for item in rows:
        key=item['id']
        unique.add(key)
        label=item['kind'] if lang else item['deck'].split('::')[-1]
        if not lang:added[key]=(day(key),label,1)
        if item['first']:first[key]=(datetime.fromisoformat(item['first']).date(),label,1)
        for ts,ms in item.pop('logs'):
            natural=datetime.fromtimestamp(ts/1000,TZ).date()
            auto[natural]+=ms/1000
            reviews.append((natural,label,ms/1000))
    docs=[]
    now=datetime.now(TZ).date()
    if lang:
        events=focus.language_events(state,title,auto)
        labels=focus.ACTS
        sub='按上海自然日汇总。Anki 默认采用答题时长，同日手动复习优先。视频与音频包含已分类的 DMS 时长。'
        sub+=f' 现有 {len(unique):,} 条笔记 · 作答 {len(reviews):,} 次。'
        pending=sum(r['seconds'] for r in state['immersions'] if r['language']==title and r['activity']=='待分类')
        if pending:sub+=' 尚有 '+focus.fmt(pending)+' 沉浸待分类，未计入。'
        if not any(i["kind"]=="自主挖词" for i in rows):sub+=' 当前没有挖词记录，预制词库不计作挖词。'
    elif state is not None:
        events=list(focus.manual(state,'其他' if title=='其他学科' else title))
        labels,events=group_events(events)
        sub='按专注标签统计已结束的有效时长，含手动补录。Anki 答题单列，不加入专注时间。'
    if state is not None:
        start=min([now]+[d for d,k,v in events])
        docs.append(chart(title,events,labels or ['专注'],start,now,'学习时间',sub,0))
    if not lang and reviews:
        labels,values=group_events(reviews)
        sub=f'现有 {len(unique):,} 张卡片 · 作答 {len(reviews):,} 次。答题时间单列。'
        docs.append(chart(title,values,labels,min(d for d,k,v in values),now,'学习时间',sub,1).replace('学习时间',' Anki 答题时间'))
    start=min([today]+[d for d,k,v in list(added.values())+list(first.values())])
    counts=[]
    for seq,series in enumerate([added,first],2):
        if not series:continue
        labels,values=group_events(list(series.values()))
        if lang:labels=['自主挖词','预制词库']+(['待分类'] if any(v[1]=='待分类' for v in values) else [])
        kind='制卡' if seq==2 else ('新学笔记数' if lang else '新学卡片数')
        desc='按现存卡片创建日统计。' if seq==2 else '新学表示首次有效作答，不代表已经掌握。每周日均按该段自然日数计算，含零学习日。'
        doc=chart(title,values,labels,start,today,kind,desc+f' 按 Anki {roll} 时换日。',seq)
        if lang:doc=doc.replace(title+kind+'趋势',title+'新词学习趋势')
        counts.append(doc)
    if not separate:return combine(docs+counts)
    if lang or title=='计算机':return combine(docs),combine(counts) if counts else None
    return combine(docs+counts),None

def group_events(events):
    totals=Counter()
    for _,name,n in events:totals[name]+=n
    labels=list(totals)
    if len(labels)>5:
        labels=[k for k,_ in totals.most_common(4)]+['其余']
        events=[(d,k if k in labels[:4] else '其余',v) for d,k,v in events]
    return labels,events

def combine(docs):
    doc=docs[0]
    for i,extra in enumerate(docs[1:],1):
        style=extra.split('<style>')[1].split('</style>')[0]
        body=extra.split('<body>')[1].split('</body>')[0]
        doc=doc.replace('</head>','<style>'+style+'</style></head>').replace('</body>','<div style="height:36px"></div>'+body+'</body>')
    return doc.replace('</head>','<script>'+D3+'</script></head>')


def focus_page(state,today):
    import focus as f
    from datetime import date
    manual=[(d,t,s) for d,t,s in f.events(state)]
    immersion=[(date.fromisoformat(r['date']),r['language'],r['seconds']) for r in state['immersions'] if r['language']!='忽略' and r['activity'] in f.MEDIA]
    docs=[]
    for seq,(title,events,sub) in enumerate([
        ('专注',manual,'只统计已结束的本机计时，扣除暂停时间，按自然日切分。'),
        ('语言沉浸',immersion,'按 DMS 的 asbplayer 独立窗口使用时长统计，可能包含暂停。与专注时长分开。')]):
        if not events:continue
        labels=[k for k,_ in Counter(t for _,t,_ in events).most_common()]
        if len(labels)>5:
            labels=labels[:4]+['其他标签']
            events=[(d,k if k in labels[:4] else labels[-1],v) for d,k,v in events]
        # Use safe internal names inside script strings. Labels are escaped in the template.
        first=min(min(d for d,_,_ in events),today-timedelta(days=6))
        doc=chart(title,events,labels,first,today,'学习时间',sub,seq)
        doc=doc.replace(title+'学习时间趋势',title+'时间趋势')
        doc=doc.replace('累计学习时间','累计'+title+'时间')
        docs.append(doc)
    table=[]
    for r in state['history']:
        date1=f.dt(r['start']).strftime('%Y-%m-%d %H:%M') if 'start' in r else r['date']
        date2=f.dt(r['end']).strftime('%m-%d %H:%M') if 'end' in r else '—'
        domain,activity=f.category(state,r)
        table.append((date1,date2,r['tag']+' · '+domain+(' / '+activity if domain in f.LANGS else ''),f.fmt(r['seconds']),r['note']))
    for r in state['immersions']:
        if r['language']!='忽略':table.append((r['date'],'—',r['language']+' · '+r['activity'],f.fmt(r['seconds']),'asbplayer · DMS'))
    detail='<main class="jp-study-page"><h2>记录明细</h2><div style="overflow:auto"><table style="width:100%;text-align:left;border-spacing:8px"><tr><th>开始 / 日期</th><th>结束</th><th>标签</th><th>有效时长</th><th>内容</th></tr>'
    detail+=''.join('<tr>'+''.join('<td style="max-width:320px;overflow-wrap:anywhere">'+html.escape(v)+'</td>' for v in row)+'</tr>' for row in sorted(table,reverse=True))+'</table></div></main>'
    if not docs and table: return '<html><head><meta charset="utf-8"></head><body>'+detail+'</body></html>'
    if not docs:
        return '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>:root{color-scheme:light dark}body{max-width:960px;margin:24px auto;padding:0 20px;font:14px/1.65 sans-serif}h2{font-size:20px}</style></head><body><h2>专注与沉浸时间</h2><p>暂无已结束的专注或已确认的沉浸记录。</p><p>从应用菜单打开「专注记录」，结束计时或确认沉浸语言后，点击「更新报告」。</p></body></html>'
    return combine(docs).replace('</body>',detail+'</body>')


def generate():
    now=datetime.now(TZ)
    pages={};state=focus.load()
    with closing(sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True,timeout=5)) as db:
        db.create_collation('unicase',lambda a,b:(a.casefold()>b.casefold())-(a.casefold()<b.casefold()))
        db.execute('pragma query_only=on');db.execute('begin')
        rec=db.execute("select val from config where key='rollover'").fetchone()
        roll=int(rec[0]) if rec else 4
        today=(now-timedelta(hours=roll)).date()
        rows={i:[i,n,d.replace('\x1f','::'),t.split(),[]] for i,n,d,t in db.execute('select c.id,c.nid,d.name,n.tags from cards c join notes n on n.id=c.nid join decks d on d.id=case when c.odid>0 then c.odid else c.did end')}
        for i,ts,m in db.execute('select cid,id,time from revlog where ease between 1 and 4 order by id'):
            if i in rows:rows[i][-1].append((ts,m))
        mined={}
        for mid,ord_ in db.execute("select distinct n.mid,f.ord from notes n join fields f on f.ntid=n.mid join cards c on c.nid=n.id join decks d on d.id=c.did where d.name like 'Lapis%' and f.name='MiscInfo'"):
            for r in load_records(db,mid,ord_,'Lapis',TZ,roll):mined[r.note_id]=r
    rules=json.loads((ROOT/'分类规则.json' if (ROOT/'分类规则.json').exists() else ROOT/'分类规则.example.json').read_text())
    groups=defaultdict(dict)
    def day(ts):return str((datetime.fromtimestamp(ts/1000,TZ)-timedelta(hours=roll)).date())
    # Resolve sibling cards together. A prebuilt sibling prevents false mining.
    resolved={}
    for cid,nid,deck,tags,logs in rows.values():
        domain,kind=classify(deck,tags,rules)
        if domain in focus.LANGS and (nid not in resolved or kind=='预制词库'):
            resolved[nid]=(domain,kind)
    for cid,nid,deck,tags,logs in rows.values():
        domain,kind=resolved.get(nid) or classify(deck,tags,rules)
        key=nid if domain in focus.LANGS else cid
        item=groups[domain].setdefault(key,dict(id=key,kind=kind,tags=tags,day=day(key),deck=deck,logs=[]))
        item['logs'].extend(logs)
        if kind=='自主挖词' and nid in mined:
            r=mined[nid]
            if r.work and not re.search(r'empty MiscInfo|https?://|[<>]|[/\\]',r.work,re.I) and len(r.work)<100:
                item['hint']=[{'anime':'动画','novel':'小说','audiobook':'有声书'}.get(r.source_category,'其他'),r.work]
    data={};extra={}
    for name in ('计算机','英语','日语','其他学科'):
        items=data[name]=list(groups[name].values())
        for i in items:
            logs=i['logs']
            i.update(first=day(min(logs)[0]) if logs else '',reviews=len(logs),seconds=sum(m for _,m in logs)/1000)
        pages[name],extra[name]=trend(name,items,today,roll,state,separate=True)
    pages['专注记录']=focus_page(state,now.date())
    template=chart('主题',[],['SERIES'+str(i) for i in range(5)],today-timedelta(days=180),today,'挖词','说明文字',9)
    template=re.sub(r'const (weeklyInput|cumulativeInput) = .*?;',r'const \1 = [];',template)
    focus_totals=Counter()
    for _,tag,seconds in focus.manual(state,'计算机'):focus_totals[tag]+=seconds
    bundle=dict(focusTotals=focus_totals,version=4,date=now.strftime('%Y-%m-%d %H:%M'),today=str(today),roll=roll,
                pages=pages,d3=D3,extra=extra,data=data,template=template)
    # The browser needs only mined notes and computer cards for drill-down.
    data.pop('其他学科')
    for lang in focus.LANGS:data[lang]=[i for i in data[lang] if i['kind']=='自主挖词']
    result=json.dumps(bundle,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    with tempfile.NamedTemporaryFile('w',encoding='utf8',dir=ROOT,delete=False) as f:
        f.write(SHELL.replace('{"pages":{}}',result,1))
    os.replace(f.name,REPORT)
    print(now.isoformat(),len(rows),'cards',sum(i['kind']=='自主挖词' for l in focus.LANGS for i in data[l]),'mined',list(pages),flush=True)
if __name__=='__main__':
    os.umask(0o077)
    generate()
    if '--open' in sys.argv or len(sys.argv)==1:webbrowser.open(REPORT.as_uri())
    while '--watch' in sys.argv:
        time.sleep(10800)
        try:generate()
        except Exception as e:print(e,file=sys.stderr,flush=True)

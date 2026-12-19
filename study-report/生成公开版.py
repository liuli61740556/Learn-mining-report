"""Build a static, aggregate-only snapshot. No publishing or network access."""
from pathlib import Path
import json,re,html,sys
from collections import Counter,defaultdict
root=Path(__file__).resolve().parent
src=root/'报告程序'
out=Path(sys.argv[1])
out.mkdir(exist_ok=True,parents=True)
report=(root/'学习报告.html').read_text()
b=json.loads(re.search(r'id="reports">(.*?)</script>',report,re.S)[1])
# Never pass through arbitrary tag or deck strings. New public labels need review.
policy=json.loads((root/'公开范围.json').read_text()) if (root/'公开范围.json').exists() else {}
subjects=policy.get('subjects',{})
works=policy.get('works',{})
activities=['Anki 复习','有字幕视频','无字幕视频','阅读','音频沉浸']
result={'date':b['date'][:10],'studyDay':b['today'],'subjects':{},'mining':{}}
def daily(doc,subject):
    charts={}
    for part in doc.split('<header class="jp-study-header">')[1:]:
        title=re.search('<h2>(.*?)</h2>',part)[1]
        metric=next(t for t in ['答题时间','学习时间','制卡','新学卡片数','新词学习'] if t in title)
        amounts=json.loads(re.search('const cumulativeInput = (.*?);',part)[1])
        keys=json.loads(re.search('const order = (.*?);',part)[1])
        names=re.findall(r'<span>([^<>]+)累计 <strong>',part)
        assert len(names)==len(keys)
        if subject in ['英语','日语']:
            labels=activities if metric=='学习时间' else ['自主挖词','预制词库','待分类'][:len(keys)]
            assert labels==names
        else:
            labels=[subjects.get(html.unescape(n),'其他') for n in names]
        rows=[]
        for before,after in zip(amounts,amounts[1:]):
            values=Counter()
            for k,label in zip(keys,labels):
                delta=after[k]-before[k]
                values[label]+=round(delta*3600 if '时间' in metric else delta)
            if sum(values.values()):rows.append([after['d'],dict(values)])
        charts[metric]=rows
    return charts
for subject in ['计算机','英语','日语','其他学科']:
    result['subjects'][subject]=daily(b['pages'][subject]+(b['extra'][subject] or ''),subject)
for lang in ['英语','日语']:
    totals=defaultdict(Counter)
    for note in b['data'][lang]:
        if note['kind']!='自主挖词':continue
        matches=set()
        for tag in note['tags']:
            parts=tag.split('::')
            if parts[0] in works:
                matches.add((parts[0],parts[1] if len(parts)>1 and parts[1] in works[parts[0]] else '未标注作品'))
        if not matches:matches.add(('未分类','未标注作品'))
        media={m for m,w in matches}
        named={w for m,w in matches if w!='未标注作品'}
        medium=next(iter(media)) if len(media)==1 else '多来源'
        work='多来源' if len(named)>1 or len(media)>1 else next(iter(named),'未标注作品')
        totals[note['day'],medium,work]['added']+=1
        if note['first']:totals[max(note['day'],note['first']),medium,work]['learned']+=1
    result['mining'][lang]=[[*k,v['added'],v['learned']] for k,v in sorted(totals.items())]
assert re.fullmatch(r'\d{4}-\d\d-\d\d',result['date'])
payload=json.dumps(result,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
assert not re.search(r'\d{11}|yomitan|::|<script|[0-9]{2}:[0-9]{2}',payload)
(out/'index.html').write_text((src/'public/index.html').read_text().replace('/*DATA*/',payload))
viewer=(src/'viewer.html').read_text().replace('/*VIEWER*/',(src/'viewer.js').read_text())
viewer=viewer.replace('<nav id="bar">','<nav><a href="/">← 返回学习概览</a><small>本地分析 · 文件仅在当前页面中读取</small></nav><nav id="bar">').replace('下次访问会打开上次载入的版本。','离开或刷新本页即关闭当前报告。').replace("display(value);put('last',value)","display(value)").replace("if(db){let q=db.transaction('report').objectStore('report').get('last');q.onsuccess=()=>{if(q.result&&!active)display(q.result)}}",'')
(out/'analyze.html').write_text(viewer)
print(result['date'],len(payload),{k:sum(v[3] for v in a) for k,a in result['mining'].items()})

"""Local focus ledger. DMS is read only, using the current committed Bolt tree."""
import os,json,struct,time,tempfile
from pathlib import Path
from datetime import datetime,date,timedelta
from zoneinfo import ZoneInfo
TZ=ZoneInfo("Asia/Shanghai")
HOME=Path(os.environ.get("XDG_DATA_HOME") or Path.home()/".local/share")/"study-focus"
FILE=HOME/"records.json"
DMS=Path(os.environ.get("XDG_STATE_HOME") or Path.home()/".local/state")/"dms/wellbeing/db"
APP="chrome-gipiednaklmbgpflhedhoeckagnafegb-Default"
DEFAULT=["计算机","英语阅读","日语阅读","渐进阅读","其他阅读"]
def load():
    if FILE.exists():return migrate(json.loads(FILE.read_text()))
    return migrate(dict(active=None,history=[],immersions=[],tags=DEFAULT.copy(),last=DEFAULT[0]))
def save(state):
    migrate(state)
    if FILE.exists() and json.loads(FILE.read_text()).get('version',1)<2:
        backup=HOME/'records.before-v2.json'
        if not backup.exists():
            with backup.open('xb') as b:b.write(FILE.read_bytes())

    HOME.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',dir=HOME,delete=False) as f:
        json.dump(state,f,ensure_ascii=False,indent=2)
        f.flush();os.fsync(f.fileno())
    os.replace(f.name,FILE)
    write_bar(state)

def write_bar(state):
    r=state['active']
    since=r['parts'][-1][1] if r else None
    running=bool(r and since is None)
    status=dict(mode='running' if running else 'paused' if r else 'idle',
                elapsed=sum(b-a for a,b in r['parts'] if b is not None) if r else 0,
                since=r['parts'][-1][0] if running else 0)
    HOME.mkdir(mode=0o700,parents=True,exist_ok=True)
    bar=HOME/'bar.json'
    encoded=json.dumps(status)
    if bar.exists() and bar.read_text()==encoded:return
    with tempfile.NamedTemporaryFile('w',dir=HOME,delete=False) as f:
        f.write(encoded)
    os.replace(f.name,bar)

def edit_tag(st,old,new):
    tags=st['tags']
    active=st['active']
    if new is None:
        if len(tags)==1:raise ValueError('请至少保留一个常用标签')
        if active and active['tag']==old:raise ValueError('请先切换当前计时的标签')
        tags.remove(old)
    else:
        if not new:raise ValueError('标签名称不能为空')
        if new==old:return
        if new in tags or any(r['tag']==new for r in st['history']):raise ValueError('已有同名标签或历史记录')
        tags[tags.index(old)]=new
        st['categories'][new]=st['categories'].pop(old,guess(old))
        for r in st['history']+([active] if active else []):
            if r['tag']==old:r['tag']=new
    if st['last']==old:st['last']=new or tags[0]

def dt(t):return datetime.fromtimestamp(t,TZ)
def fmt(s):
    s=int(s)
    return f"{s//3600:02}:{s//60%60:02}:{s%60:02}"
def duration(r,t):
    return sum(max(0,(b if b is not None else t)-a) for a,b in r['parts'])
def transition(st,action,tag,note,t=None):
    t=time.time() if t is None else t
    r=st['active']
    if action=='start' and not r:
        r=st['active']=dict(id=uuid4().hex,start=t,parts=[[t,None]])
    elif not r:raise ValueError("没有计时")
    elif action=='resume' and r['parts'][-1][1] is not None:r['parts'].append([t,None])
    elif action in ('pause','finish'):
        if r['parts'][-1][1] is None:r['parts'][-1][1]=max(t,r['parts'][-1][0])
    else:raise ValueError("计时状态有误")
    r.update(tag=tag,note=note.strip())
    st['last']=tag
    if action=='finish':
        r.update(end=t,seconds=duration(r,t))
        st['history'].append(r);st['active']=None
from uuid import uuid4
from copy import deepcopy
from collections import Counter
import math,re
LANGS=['英语','日语']
DOMAINS=['计算机',*LANGS,'其他']
MEDIA=['有字幕视频','无字幕视频','音频沉浸']
REVIEW='Anki 复习'
ACTS=[REVIEW,*MEDIA[:2],'阅读',MEDIA[2]]
def guess(tag):
    if re.search(r'计算机|c\+\+|深度学习|算法|python|编程|数据结构',tag,re.I):return ['计算机','学习']
    for lang in LANGS:
        if tag.startswith(lang):
            return [lang,next((k for k in ACTS if k in tag),REVIEW if '复习' in tag else '音频沉浸' if '音频' in tag else '阅读')]
    return ['其他','阅读' if '阅读' in tag else '学习']
def migrate(st):
    st['version']=2
    cats=st.setdefault('categories',{})
    for t in st['tags']:cats.setdefault(t,guess(t))
    for r in st['history']+st['immersions']+([st['active']] if st['active'] else []):
        if 'id' not in r:r['id']=uuid4().hex
        if 'language' in r:r.setdefault('activity','待分类' if r['language']!='忽略' else '忽略')
        else:cats.setdefault(r['tag'],guess(r['tag']))
    return st
def category(st,r):
    return r.get('category') or st['categories'].get(r['tag'],guess(r['tag']))
def split_days(r):
    if not r.get('parts'):
        yield date.fromisoformat(r['date']),r['seconds']
        return
    raw=duration(r,0)
    scale=r['seconds']/raw if raw else 0
    for a,b in r['parts']:
        while a<b:
            d=dt(a).date()
            stop=min(b,datetime.combine(d+timedelta(days=1),datetime.min.time(),TZ).timestamp())
            yield d,(stop-a)*scale
            a=stop
def events(st):
    for r in st['history']:
        for d,s in split_days(r):yield d,r['tag'],s
def manual(st,domain):
    for r in st['history']:
        area,kind=category(st,r)
        if area!=domain:continue
        for d,s in split_days(r):yield d,kind if domain in LANGS else r['tag'],s
def language_events(st,lang,anki):
    result=Counter()
    for d,k,s in manual(st,lang):result[d,k]+=s
    for d,s in anki.items():result.setdefault((d,REVIEW),s)
    for r in st['immersions']:
        if r['language']==lang and r['activity'] in MEDIA:
            result[date.fromisoformat(r['date']),r['activity']]+=r['seconds']
    return [(d,k,s) for (d,k),s in result.items()]
def stamp(day,clock):
    x=datetime.fromisoformat(day+'T'+clock).replace(tzinfo=TZ)
    return x.timestamp()
def seconds(text):
    v=text.strip()
    if ':' in v:
        a,b=v.split(':')
        if not a.isdigit() or not b.isdigit() or int(b)>=60:raise ValueError('时长请填分钟或 分:秒')
        n=int(a)*60+int(b)
    else:n=float(v)*60
    if not math.isfinite(n) or n<0:raise ValueError('时长无效')
    return round(n,3)
def minutes(n):
    v=round(n)
    return f'{v//60}:{v%60:02}'
def make_entry(st,old,day,tag,cat,note,start=None,end=None,amount=None):
    d=date.fromisoformat(day)
    if d>dt(time.time()).date() or d.year<1970:raise ValueError('请检查日期')
    r=dict(id=old['id'] if old else uuid4().hex,tag=tag,note=note.strip(),date=day,parts=[])
    if cat!=st['categories'].get(tag):r['category']=cat
    if old:r['original']=old.get('original') or deepcopy(old)
    if start is not None:
        if not end or end<=start or end>time.time()+1:raise ValueError('结束必须晚于开始且不能晚于现在')
        original=r.get('original',{})
        parts=original.get('parts',[])
        gaps=[(a[1],b[0]) for a,b in zip(parts,parts[1:])]
        if parts and parts[-1][1]<original['end']:gaps.append((parts[-1][1],original['end']))
        if parts:
            shift=(d-dt(original['start']).date()).days*86400
            gaps=[(a+shift,b+shift) for a,b in gaps]
        cursor=start
        for a,b in gaps:
            if b<=cursor or a>=end:continue
            if a>cursor:r['parts'].append([cursor,a])
            cursor=max(cursor,b)
        if cursor<end:r['parts'].append([cursor,end])
        if not r['parts']:raise ValueError('所选区间全部在暂停期间')
        r.update(start=start,end=end)
        if amount is None:amount=duration(r,0)
        elif amount>end-start+1:raise ValueError('有效时长不能超过起止区间，请修改结束时间')
    elif amount is None or amount>86400:raise ValueError('请填写当天有效分钟数')
    if amount<0 or (not amount and cat[1]!=REVIEW and not old):raise ValueError('有效时长须大于零')
    r['seconds']=amount
    return r
def overlaps(st,r):
    for x in st['history']+([st['active']] if st['active'] else []):
        if x['id']==r['id']:continue
        if any(a<(y or time.time()) and b>z for a,b in r['parts'] for z,y in x['parts']):return True
    return False

def parse_bolt(raw):
    def get(fmt,pos):return struct.unpack_from('<'+fmt,raw,pos)
    size=get('I',24)[0]
    if size not in (4096,8192,16384,32768,65536):raise ValueError("DMS 页大小未知")
    metas=[]
    for off in [16,size+16]:
        magic,ver,ps,_,root,_,_,n,tx,check=get('IIIIQQQQQQ',off)
        h=14695981039346656037
        for x in raw[off:off+56]:h=((h^x)*1099511628211)&0xffffffffffffffff
        if magic==0xed0cdaed and ver==2 and ps==size and check==h:metas.append((tx,root,n))
    _,root,limit=max(metas)
    def entries(pg,depth=0):
        if depth>24 or not 2<=pg<limit:raise ValueError('DMS 目录异常')
        off=pg*size
        num,flag,count,overflow=get('QHHI',off)
        if num!=pg or flag not in (1,2):raise ValueError('DMS 页异常')
        for i in range(count):
            p=off+16+i*16
            if flag==1:yield from entries(get('IIQ',p)[2],depth+1)
            else:
                typ,start,k,v=get('IIII',p)
                x=p+start
                yield raw[x:x+k],raw[x+k:x+k+v]
    bucket=dict(entries(root))[b'days']
    dayroot=struct.unpack_from('<Q',bucket)[0]
    result={}
    for key,value in entries(dayroot):
        row=json.loads(value)
        if row['date']!=key.decode():raise ValueError("DMS 日期异常")
        sec=int((row.get('apps') or {}).get(APP,0))
        if sec>0:result[row['date']]=sec
    return result
def usage():
    for _ in range(4):
        a=DMS.read_bytes()
        if a[:8192]==DMS.read_bytes()[:8192]:return parse_bolt(a)
    raise ValueError("DMS 正在写入，请稍后重试")
def pending(st,totals):
    left=totals.copy()
    for r in st['immersions']:
        d=r['date'];left[d]=left.get(d,0)-r['seconds']
    return [(d,s) for d,s in sorted(left.items(),reverse=True) if s>0]
def assign(st,d,seconds,lang,totals,kind='有字幕视频',old=None):
    limit=dict(pending(st,totals)).get(d,0)+(old['seconds'] if old else 0)
    if seconds<=0 or seconds>limit:raise ValueError('超出可分配时长')
    if kind not in MEDIA:raise ValueError('请选择媒体类型')
    row=dict(id=old['id'] if old else uuid4().hex,date=d,seconds=seconds,language=lang,activity=kind if lang!='忽略' else '忽略')
    if old:st['immersions'][st['immersions'].index(old)]=row
    else:st['immersions'].append(row)

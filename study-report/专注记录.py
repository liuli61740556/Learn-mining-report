#!/usr/bin/python
import sys,os,time,subprocess
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'报告程序'))
import focus as f
import gi
gi.require_version('Gtk','4.0')
gi.require_version('Adw','1')
from gi.repository import Gtk,Adw,GLib,Gdk,Gio
def box(horizontal=False,gap=10):
    return Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL if horizontal else Gtk.Orientation.VERTICAL,spacing=gap)
def label(t,*styles):
    w=Gtk.Label(label=t);w.set_css_classes(list(styles));return w
def button(t,fn,*css):
    w=Gtk.Button(label=t)
    for c in css:w.add_css_class(c)
    w.connect('clicked',lambda _:fn());return w
def margin(w,n):
    for edge in ['start','end','top','bottom']:getattr(w,'set_margin_'+edge)(n)
    return w
def clear(w):
    while w.get_first_child():w.remove(w.get_first_child())
def bar_visibility(action):
    try:
        subprocess.Popen(['/usr/sbin/dms','ipc','call','widget',action,'studyFocus'],
                         stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    except OSError:
        pass

def picker(values,value):
    w=Gtk.DropDown.new_from_strings(values)
    w.set_selected(values.index(value) if value in values else 0)
    return w
def selected(w):return w.get_selected_item().get_string()
def field(body,name,widget):
    row=box(True);body.append(row)
    title=label(name);title.set_xalign(0);title.set_width_chars(10)
    row.append(title);widget.set_hexpand(True);row.append(widget)
    return widget
def classification(body,initial):
    area=field(body,'所属领域',picker(f.DOMAINS,initial[0]))
    kind=field(body,'活动',picker(f.ACTS,initial[1]))
    hint=label('手动复习将替代当天该语言的自动答题时长。','sub')
    body.append(hint)
    def refresh(*_):
        language=selected(area) in f.LANGS
        kind.get_parent().set_visible(language)
        hint.set_visible(language and selected(kind)==f.REVIEW)
    area.connect('notify::selected',refresh);kind.connect('notify::selected',refresh)
    def setcat(cat):
        area.set_selected(f.DOMAINS.index(cat[0]))
        kind.set_selected(f.ACTS.index(cat[1]) if cat[1] in f.ACTS else 3);refresh()
    def read():return [selected(area),selected(kind) if selected(area) in f.LANGS else '学习']
    setcat(initial)
    return read,setcat

class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id='local.maen.StudyFocus')
        self.win=None
        action=Gio.SimpleAction.new('quit-focus',None)
        action.connect('activate',self.exit_focus)
        self.add_action(action)
    def exit_focus(self,*_):
        st=self.state if self.win else f.load()
        r=st['active']
        if r and r['parts'][-1][1] is None:
            f.transition(st,'pause',r['tag'],r['note'])
            f.save(st)
        bar_visibility('hide')
        self.quit()
    def do_activate(self):
        bar_visibility('reveal')
        if self.win:self.win.present();return
        self.state=f.load();self.tag=self.state['last']
        self.win=Adw.ApplicationWindow(application=self,title='专注记录',default_width=420,resizable=False)
        provider=Gtk.CssProvider()
        provider.load_from_string('''.timer{font-size:54px;font-weight:500;font-feature-settings:"tnum";letter-spacing:1px;}
        .chip{border-radius:20px;padding:5px 12px;font-size:14px;}
        .action{min-height:34px;font-weight:bold;}.note{padding:6px 9px;}
        .sub{font-size:13px;opacity:0.75;}''')
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(),provider,600)
        self.view=Adw.ToastOverlay();self.win.set_content(self.view)
        root=box(gap=0);self.view.set_child(root)
        head=Adw.HeaderBar();head.add_css_class('flat');root.append(head)
        hist=Gtk.Button(icon_name='document-open-recent-symbolic',tooltip_text='专注时间线')
        hist.connect('clicked',lambda _:self.history());head.pack_start(hist)
        head.pack_end(button("管理标签",self.manage,"flat"))
        self.body=margin(box(gap=14),21);self.body.set_margin_top(6);root.append(self.body)
        self.clock=label('00:00:00','timer');self.body.append(self.clock)
        self.status=label('','sub');self.body.append(self.status)
        self.chips=box(gap=6);self.body.append(self.chips)
        self.note=Gtk.Entry(placeholder_text='本次专注内容（可选）',max_length=300)
        self.note.add_css_class('note');self.body.append(self.note)
        if self.state['active']:self.note.set_text(self.state['active']['note'])
        self.note.connect('changed',self.changed)
        actions=box(True);actions.set_homogeneous(True);self.body.append(actions)
        self.main=button('开始',self.toggle,'suggested-action','action','pill');actions.append(self.main)
        self.end=button('结束',self.finish,'action','pill');actions.append(self.end)
        foot=box(True,6);self.body.append(foot)
        self.dms=button('沉浸',self.immersion,'flat');foot.append(self.dms)
        foot.append(Gtk.Box(hexpand=True))
        self.report=button('更新报告',self.generate,'flat');foot.append(self.report)
        self.refresh();self.win.present()
        GLib.timeout_add(500,self.tick)
    def message(self,t):self.view.add_toast(Adw.Toast(title=t,timeout=3))
    def changed(self,*_):
        r=self.state['active']
        if r:
            r.update(tag=self.tag,note=self.note.get_text());self.state['last']=self.tag;f.save(self.state)
    def select(self,tag):
        self.tag=tag;self.changed();self.draw_tags()
    def draw_tags(self):
        clear(self.chips)
        tags=self.state['tags']
        for i,s in enumerate(tags+[None]):
            if i%3==0:
                row=box(True,6);row.set_homogeneous(True);self.chips.append(row)
            if s is None:
                row.append(button('＋ 标签',self.new_tag,'chip','flat'));continue
            w=button(s,lambda t=s:self.select(t),'chip')
            if s==self.tag:w.add_css_class('suggested-action')
            row.append(w)
    def manage(self):
        win,items=self.popup('管理常用标签')
        def redraw():
            clear(items)
            items.append(label('改名会同步历史记录，删除只移除常用标签。','sub'))
            for t in self.state['tags']:
                row=box(True,6);items.append(row)
                name=label(t);name.set_hexpand(True);name.set_xalign(0);row.append(name)
                row.append(button('归类 · '+self.state['categories'][t][0],lambda tag=t:classify(tag),'flat'))
                row.append(button('改名',lambda tag=t:edit(tag,False),'flat'))
                row.append(button('删除',lambda tag=t:edit(tag,True),'flat','error'))
        def classify(t):
            dlg=Adw.AlertDialog(heading='标签归类 · '+t,body='同步应用到此标签的历史记录，单独修改过分类的记录除外。')
            body=box();read,_=classification(body,self.state['categories'][t]);dlg.set_extra_child(body)
            dlg.add_response('cancel','取消');dlg.add_response('ok','保存')
            def commit(_,v):
                if v=='ok':
                    self.state['categories'][t]=read();f.save(self.state);redraw()
            dlg.connect('response',commit);dlg.present(win)
        def edit(old,remove):
            dlg=Adw.AlertDialog(heading='移除「'+old+'」？' if remove else '修改标签名称')
            entry=Gtk.Entry(max_length=8,text=old)
            if remove:
                dlg.set_body('过去的专注记录会保留原标签。')
            else:
                dlg.set_body('历史记录也会使用新名称。')
                dlg.set_extra_child(entry);entry.set_activates_default(True)
            dlg.add_response('cancel','取消');dlg.add_response('ok','删除' if remove else '保存')
            dlg.set_default_response('cancel' if remove else 'ok')
            if remove:dlg.set_response_appearance('ok',Adw.ResponseAppearance.DESTRUCTIVE)
            def commit(_,response):
                if response!='ok':return
                new=None if remove else entry.get_text().strip()
                try:f.edit_tag(self.state,old,new)
                except ValueError as exc:
                    warn(str(exc))
                    return
                if self.tag==old:self.tag=new or self.state['last']
                f.save(self.state);self.draw_tags();redraw()
            dlg.connect('response',commit);dlg.present(win)
        def warn(msg):
            dlg=Adw.AlertDialog(heading=msg);dlg.add_response('ok','知道了');dlg.present(win)
        redraw()

    def new_tag(self):
        dialog=Adw.AlertDialog(heading='添加常用标签')
        entry=Gtk.Entry(max_length=8,placeholder_text='如 C++、英文论文')
        panel=box();panel.append(entry);read,setcat=classification(panel,['其他','学习'])
        entry.connect('changed',lambda *_:setcat(f.guess(entry.get_text().strip())))
        dialog.set_extra_child(panel);dialog.add_response('cancel','取消');dialog.add_response('add','添加')
        dialog.set_default_response('add');entry.set_activates_default(True)
        def done(d,res):
            t=entry.get_text().strip()
            if res!='add' or not t:return
            if t not in self.state['tags']:
                self.state['tags'].append(t);self.state['categories'][t]=read()
            self.select(t);f.save(self.state)
        dialog.connect('response',done);dialog.present(self.win)
    def act(self,a):
        f.transition(self.state,a,self.tag,self.note.get_text())
        f.save(self.state);self.refresh()
    def toggle(self):
        r=self.state['active']
        self.act('start' if not r else 'pause' if r['parts'][-1][1] is None else 'resume')
    def finish(self):
        import copy
        draft=copy.deepcopy(self.state)
        f.transition(draft,'finish',self.tag,self.note.get_text())
        r=draft['history'][-1]
        def commit():
            self.state=draft;f.save(self.state);self.refresh();self.note.set_text('')
            self.message('已记录  '+r['tag']+'  '+f.fmt(r['seconds']))
        hints=[]
        if f.overlaps(draft,r):hints.append('与现有的手动记录重叠，可在时间线修正。')
        if f.category(draft,r)[1]==f.REVIEW:hints.append('当天该语言的手动复习合计将替代 Anki 答题时长。')
        if hints:self.ask(self.win,'结束专注？',' '.join(hints),commit,'保存')
        else:commit()
    def tick(self):
        r=self.state['active']
        self.clock.set_text(f.fmt(f.duration(r,time.time()) if r else 0))
        return True
    def refresh(self):
        r=self.state['active'];running=r and r['parts'][-1][1] is None
        self.main.set_label('开始' if not r else '暂停' if running else '继续')
        self.end.set_visible(bool(r))
        today=f.dt(time.time()).date()
        self.status.set_text(('计时中 · 关闭窗口仍计时' if running else '已暂停 · 暂停期间不计时') if r else '今日已专注  '+f.fmt(sum(v for d,_,v in f.events(self.state) if d==today)))
        try:
            self.totals=f.usage();self.error=False
        except Exception:
            self.totals={};self.error=True
        n=self.unconfirmed()
        self.dms.set_label('沉浸记录'+(' · '+str(n)+' 待确认' if n else ''))
        self.tick();self.draw_tags()
    def popup(self,title):
        win=Adw.Window(title=title,transient_for=self.win,modal=True,default_width=440,default_height=420)
        body=box(gap=0);body.append(Adw.HeaderBar());win.set_content(body)
        area=Gtk.ScrolledWindow(vexpand=True,hscrollbar_policy=Gtk.PolicyType.NEVER)
        body.append(area);items=margin(box(gap=12),18);area.set_child(items)
        win.present();return win,items
    def ask(self,win,title,text,fn,ok='确定'):
        dlg=Adw.AlertDialog(heading=title,body=text)
        dlg.add_response('cancel','取消');dlg.add_response('ok',ok)
        if ok=='删除':dlg.set_response_appearance('ok',Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.connect('response',lambda _,v:fn() if v=='ok' else None);dlg.present(win)
    def warn(self,win,text):
        dlg=Adw.AlertDialog(heading=text);dlg.add_response('ok','知道了');dlg.present(win)
    def history(self):
        win,items=self.popup('专注时间线')
        win.set_default_size(490,560)
        def draw():
            clear(items)
            items.append(button('＋ 补录学习时间',lambda:self.editor(win,draw),'suggested-action','pill'))
            items.append(label('点记录可修改，Anki 手动复习将替代当天自动时长。','sub'))
            days={}
            for r in self.state['history']+self.state['immersions']:
                if r.get('language')=='忽略':continue
                d=r.get('date') or str(f.dt(r['start']).date())
                days.setdefault(d,[]).append(r)
            for d,records in sorted(days.items(),reverse=True):
                head=box(True);items.append(head)
                title=label(d+'  周'+'一二三四五六日'[f.date.fromisoformat(d).weekday()],'heading')
                title.set_hexpand(True);title.set_xalign(0);head.append(title)
                head.append(button('＋ 补录',lambda d=d:self.editor(win,draw,day=d),'flat'))
                unspecified=False
                for r in sorted(records,key=lambda x:x.get('start',float('inf'))):
                    if 'start' not in r and not unspecified:
                        unspecified=True;items.append(label('未指定时间','sub'))
                    media='language' in r
                    if media:
                        title=r['language']+' · '+r['activity'];info='asbplayer · DMS'
                    else:
                        domain,activity=f.category(self.state,r)
                        title=r['tag']+' · '+(domain if activity=='学习' else domain+' / '+activity)
                        info=r['note']
                    if 'start' in r:
                        a,b=f.dt(r['start']),f.dt(r['end'])
                        info=a.strftime('%H:%M')+' — '+b.strftime('%H:%M' if a.date()==b.date() else '%m-%d %H:%M')+'   '+info
                    cell=box(gap=3);row=box(True);cell.append(row)
                    text=Gtk.Label(label=title,xalign=0,hexpand=True,wrap=True,max_width_chars=26)
                    row.append(text);row.append(label(f.fmt(r['seconds']),'heading'))
                    if info:cell.append(Gtk.Label(label=info,xalign=0,wrap=True,wrap_mode=2,max_width_chars=38,css_classes=['sub']))
                    row.append(Gtk.Image(icon_name='document-edit-symbolic'))
                    w=Gtk.Button(child=cell,css_classes=['flat'],tooltip_text='编辑记录')
                    w.connect('clicked',lambda _,r=r:self.media_edit(win,draw,r['date'],r['seconds'],r) if 'language' in r else self.editor(win,draw,r))
                    items.append(w)
                items.append(Gtk.Separator())
        draw()
    def editor(self,parent,redraw,old=None,day=None):
        win,body=self.popup('编辑记录' if old else '补录学习时间')
        win.set_transient_for(parent);win.set_default_size(455,620)
        now=f.dt(time.time());timed=old and 'start' in old
        a,b=(f.dt(old['start']),f.dt(old['end'])) if timed else (now-f.timedelta(minutes=30),now)
        day=day or (str(a.date()) if timed else old['date'] if old else str(now.date()))
        mode=picker(['只填时长','指定起止时间'],'指定起止时间' if timed else '只填时长')
        body.append(mode)
        datebox=field(body,'日期',Gtk.Entry(text=day))
        times=box();body.append(times)
        start=field(times,'开始时间',Gtk.Entry(text=a.strftime('%H:%M:%S')))
        endday=field(times,'结束日期',Gtk.Entry(text=str(b.date()) if timed else day))
        end=field(times,'结束时间',Gtk.Entry(text=b.strftime('%H:%M:%S')))
        def sync_date(*_):
            try:
                day2=f.date.fromisoformat(datebox.get_text().strip())
                endday.set_text(str(day2+(b.date()-a.date() if timed else f.timedelta())))
            except ValueError:pass
        datebox.connect('changed',sync_date)
        def show_times(*_):times.set_visible(mode.get_selected()==1)
        mode.connect('notify::selected',show_times);show_times()
        orig=f.minutes(old['seconds']) if old else ''
        amount=field(body,'有效分钟',Gtk.Entry(text=orig,placeholder_text='如 30 或 30:15'))
        body.append(label('修改起止后自动扣除暂停。清空时长可重新计算。','sub'))
        tags=self.state['tags'].copy()
        tag=old['tag'] if old else self.tag
        if tag not in tags:tags.append(tag)
        tagbox=field(body,'标签',picker(tags,tag))
        read,setcat=classification(body,f.category(self.state,old) if old else self.state['categories'][tag])
        tagbox.connect('notify::selected',lambda *_:setcat(self.state['categories'][selected(tagbox)]))
        note=field(body,'内容',Gtk.Entry(text=old['note'] if old else '',max_length=300,placeholder_text='可选'))
        def done():
            f.save(self.state);self.refresh();win.close();redraw()
        def remove():
            self.state['history'].remove(old);done()
        def save():
            try:
                d=datebox.get_text().strip()
                x=y=None
                if times.get_visible():
                    x=f.stamp(d,start.get_text().strip());y=f.stamp(endday.get_text().strip(),end.get_text().strip())
                    if timed and int(x)==int(old['start']):x=old['start']
                    if timed and int(y)==int(old['end']):y=old['end']
                txt=amount.get_text().strip()
                n=f.seconds(txt) if txt else None
                if old and txt and txt==orig:
                    n=None if x is not None and (x,y)!=(old.get('start'),old.get('end')) else old['seconds']
                cat=read()
                r=f.make_entry(self.state,old,d,selected(tagbox),cat,note.get_text(),x,y,n)
            except (ValueError,OverflowError) as exc:
                msg=str(exc)
                self.warn(win,msg if msg and not msg[0].isascii() else '请检查日期、时间和分钟数');return
            def commit():
                rows=self.state['history']
                if old:rows[rows.index(old)]=r
                else:rows.append(r)
                done()
            prompts=[]
            if f.overlaps(self.state,r):prompts.append('与已有的专注时间重叠，继续会重复计时。')
            if cat[1]==f.REVIEW:prompts.append('同一天同语言的手动复习会合计，并替代 Anki 自动时长。删除当天全部手动复习即可恢复。')
            if prompts:self.ask(win,'确认记录','\n'.join(prompts),commit,'保存')
            else:commit()
        body.append(button('保存',save,'suggested-action','pill'))
        if old:body.append(button('删除记录',lambda:self.ask(win,'删除这条记录？','不会修改 Anki 数据。',remove,'删除'),'flat','error'))
        return win
    def media_edit(self,parent,redraw,day,available,old=None):
        win,body=self.popup('分配沉浸时长');win.set_transient_for(parent)
        body.append(label(day+'   ·   可分配 '+f.fmt(available),'heading'))
        lang=field(body,'语言',picker(['日语','英语','其他'],old['language'] if old else '日语'))
        kind=field(body,'类型',picker(f.MEDIA,old['activity'] if old else f.MEDIA[0]))
        amount=field(body,'分钟或分:秒',Gtk.Entry(text=f.minutes(available)))
        body.append(label('可只分配一部分，剩余时间稍后确认。','sub'))
        def done():
            f.save(self.state);self.refresh();win.close();redraw()
        def assign(ignore=False):
            try:
                n=f.seconds(amount.get_text())
                if not n.is_integer():raise ValueError()
                f.assign(self.state,day,int(n),'忽略' if ignore else selected(lang),self.totals,selected(kind),old)
            except (ValueError,OverflowError):
                self.warn(win,'请填写可分配范围内的时间，精确到秒');return
            done()
        def undo():
            self.state['immersions'].remove(old);done()
        body.append(button('确认分配',assign,'suggested-action','pill'))
        body.append(button('忽略所填时间',lambda:assign(True),'flat'))
        if old:body.append(button('撤回分配',undo,'flat'))
        return win
    def immersion(self):
        self.refresh()
        win,items=self.popup('asbplayer · 沉浸记录')
        def draw():
            clear(items)
            items.append(label('DMS 读取失败，稍后重试' if self.error else '点击日期分配语言与类型，点击已分配项可修改。','sub'))
            pending=f.pending(self.state,self.totals)
            for d,s in pending:
                items.append(button(d+'　'+f.fmt(s)+'　待确认',lambda d=d,s=s:self.media_edit(win,draw,d,s)))
            for r in reversed(self.state['immersions']):
                t=r['date']+'  '+r['language']+' '+(r['activity'] if r['language']!='忽略' else '')+'  '+f.fmt(r['seconds'])
                items.append(button(t,lambda r=r:self.media_edit(win,draw,r['date'],r['seconds'],r),'flat'))
            if not pending and not self.state['immersions']:items.append(label('暂无沉浸记录'))
        draw()
    def unconfirmed(self):
        return len(f.pending(self.state,self.totals))+sum(r['activity']=='待分类' for r in self.state['immersions'])
    def generate(self):
        self.refresh()
        if self.unconfirmed():
            dlg=Adw.AlertDialog(heading='有待确认的沉浸时长',body='先选择语言，或只生成已确认的记录。')
            dlg.add_response('skip','直接生成');dlg.add_response('check','选择语言');dlg.set_default_response('check')
            dlg.connect('response',lambda d,r:self.immersion() if r=='check' else self.run_report() if r=='skip' else None)
            dlg.present(self.win)
        else:self.run_report()
    def run_report(self):
        try:
            subprocess.run([sys.executable,str(ROOT/'更新报告.py'),'--once'],check=True,timeout=25)
            subprocess.Popen(['xdg-open',str(ROOT/'学习报告.html')])
        except Exception:self.message('生成失败，请检查 Anki 数据库是否可用')
if __name__=='__main__':
    os.umask(0o077)
    app=App()
    if '--quit' in sys.argv:
        app.register(None)
        if app.get_is_remote():
            app.activate_action('quit-focus',None)
            app.get_dbus_connection().flush_sync(None)
        else:
            app.exit_focus()
    else:
        app.run(sys.argv)

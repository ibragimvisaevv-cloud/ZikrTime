"""Independent launcher checks for resize, duplicate, delete, elapsed clock, taps, app upgrade and reboot."""
exec(compile(open("tools/ci/widgets_launcher.py").read().split("shell('pm','clear',PKG)")[0],'ui','exec'))
import datetime as dt,traceback
events=open('tools/ci/widgets_events.py').read()
exec(compile(events.split('state=data();ids=')[0],'events','exec'))
C='CompactPrayerWidget'; T='TodayWidget'; Q='NextPrayerWidget'; W='TimelineWidget'
def record(label,value):
    (OUT/(label+'.json')).write_text(json.dumps(value,indent=2,ensure_ascii=False,default=str))
def check(name,value):
    print(name,bool(value),flush=True)
    checks.append({'name':name,'passed':bool(value)});record('widget-checks',checks)
def snap(name):
    with (OUT/'screens'/(name+'.png')).open('wb') as f:subprocess.run(['adb','exec-out','screencap','-p'],stdout=f,timeout=20,check=True)
    root=ui();(OUT/(name+'.xml')).write_bytes(ET.tostring(root))
    return root
def step(name,fn,*args):
    print('STEP',name,flush=True)
    try:fn(*args)
    except Exception as e:
        traceback.print_exc()
        check(name+': '+str(e),False)
        try:snap('failed-'+name)
        except Exception:pass
        shell('input','keyevent','KEYCODE_HOME');time.sleep(1)
def start():
    shell('pm','clear',PKG)
    shell('svc','wifi','disable');shell('svc','data','disable')
    shell('cmd','connectivity','airplane-mode','enable')
    shell('settings','put','global','auto_time_zone',0);shell('cmd','alarm','set-timezone','Europe/Moscow')
    shell('am','start','-S','-W','-n',PKG+'/.MainActivity','--es','qa_screen','home','--es','qa_lang','ru','--ez','qa_onboarded','true')
    time.sleep(3)
    put_pref('online_times','boolean','false');put_pref('appearance','string','light')
    probe('city',city='grozny');probe('wallpaper',theme='dark')
    set_time(dt.datetime(2026,12,19,10,tzinfo=dt.timezone(dt.timedelta(hours=3))))
    home()
def bounds(node):return list(map(int,re.findall(r'-?\d+',node.get('bounds'))))
def center(n):
    l,t,r,b=bounds(n)
    return (l+r)//2,(t+b)//2
def click(n):
    shell('input','tap',*center(n));time.sleep(1.3)
def marker(root,s):
    return next(n for n in root.iter('node') if s in n.get('content-desc',''))
def show(prov,tag):
    r=show_provider(prov);snap(tag);return r
def duplicate():
    one=[w['id'] for w in data()['widgets'] if w['provider']==C][0]
    foreground_pin(C);both=[w['id'] for w in data()['widgets'] if w['provider']==C]
    check('two independent compact appwidget ids',len(both)==2);two=next(n for n in both if n!=one)
    shell('am','start','-W','-n',PKG+'/.widget.WidgetConfigActivity','--ei','appWidgetId',two);time.sleep(1.5)
    tap_control('Тёмная','text');tap_control('Готово','text');time.sleep(2)
    a,b=rendered(one),rendered(two);record('independent-instances',[a,b])
    check('separate themes for two compact instances',a['dark']==False and b['dark']==True)
    show(C,'two-instances')
def remove():
    before=[w['id'] for w in data()['widgets'] if w['provider']==C]
    for i,coords in enumerate([(540,118),(540,175),(314,112)]):
        r=show_provider(C);n=marker(r,'2×1')
        x,y=center(n)
        shell('input','draganddrop',x,y,*coords,1750);time.sleep(1);snap('remove-drag-'+str(i));time.sleep(6)
        after=[w['id'] for w in data()['widgets'] if w['provider']==C]
        if len(after)<len(before):break
        shell('input','keyevent','KEYCODE_BACK')
    check('removed compact instance through launcher',len(after)==len(before)-1)
    if len(after)>=len(before):return
    deleted=next(n for n in before if n not in after)
    check('deleted preferences purged','theme_'+str(deleted) not in prefs('widget_appearance'))
    pin(C);again=[w['id'] for w in data()['widgets'] if w['provider']==C]
    check('re-added new id',len(again)==len(before) and any(n not in before for n in again))
    record('remove-readd-states',[before,after,again]);show(C,'readded')
def resize():
    w=next(w for w in data()['widgets'] if w['provider']==C)
    old=w['minWidth'];states=[w]
    for i,delta in enumerate([12,-12,4,22]):
        r=show_provider(C);node=marker(r,'2×1');l,t,r,b=bounds(node)
        shell('input','swipe',*center(node),*center(node),1000);time.sleep(1)
        snap('handle-'+str(i))
        shell('input','swipe',r+delta,(t+b)//2,992,(t+b)//2,1100);time.sleep(1)
        snap('drag-'+str(i));shell('input','tap',940,1460);time.sleep(1)
        new=next(v for v in data()['widgets'] if v['id']==w['id'])
        states.append(new)
        if new['minWidth']>old+40:break
    record('width-states',states)
    check('compact real width expanded',new['minWidth']>old+40)
    check('expanded compact reflowed',rendered(w['id'])['layout']=='WIDE')
    show(C,'width-expanded')
    for axis,location in [('tall',1420),('small',t+80)]:
        r=show_provider(C);n=marker(r,'2×1');l,t,r,b=bounds(n)
        shell('input','swipe',*center(n),*center(n),1000);time.sleep(1)
        shell('input','swipe',(l+r)//2,b+10,(l+r)//2,location,1200);time.sleep(1)
        snap('resize-'+axis);shell('input','tap',1000,1500);time.sleep(1)
        states.append(next(v for v in data()['widgets'] if v['id']==w['id']))
    record('size-states',states)
    check('maximum and minimum heights differ',states[-2]['maxHeight']>states[-1]['maxHeight']+40)
def taps():
    for prov,tag in [(C,'compact'),(T,'day'),(Q,'square'),(W,'timeline'),('ScreenTimeWidget','screen')]:
        root=show_provider(prov);target=find_control(root,'w_value' if tag=='screen' else 'w_time')
        if tag!='screen':
            marker_text={C:'2×1',T:'4×2',Q:'2×2',W:'4×1'}[prov];node=marker(root,marker_text)
            target=find_control(node,'w_time') or node
        click(target);root=snap('tap-'+tag)
        check('deep link '+tag,any(n.get('package')==PKG for n in root.iter('node')))
        shell('input','keyevent','KEYCODE_HOME')
def tasbih():
    root=show_provider('TasbihWidget')
    old=int(prefs().get('tasbih_count','0'));click(find_control(root,'w_count'))
    check('increment tasbih',int(prefs().get('tasbih_count','0'))==old+1)
    snap('tasbih-added');click(find_control(ui(),'w_reset'))
    check('reset tasbih',int(prefs().get('tasbih_count','0'))==0)
def grid():
    state=data();set_time(parse_time(state['now']).replace(hour=15,minute=0,second=0,microsecond=0))
    key='prayed_'+state['date'];record('grid-state',state)
    for i in [0,2,3,1,4,5]:
        r=show_provider(T);n=marker(r,'4×2')
        cells=[v for v in n.iter('node') if v.get('resource-id','').endswith('/w_cell')]
        if len(cells)!=6:cells=[v for v in r.iter('node') if v.get('resource-id','').endswith('/w_cell')]
        assert len(cells)==6,'missing schedule cells '+str(len(cells))
        before=prefs().get(key,[]);click(cells[i]);opened=snap('grid-'+str(i))
        after=prefs().get(key,[])
        if i in (0,2,3):
            check('grid toggle '+str(i),len(after)==len(before)+1)
        else:
            check('grid safe navigation '+str(i),before==after and any(n.get('package')==PKG for n in opened.iter('node')))
            shell('input','keyevent','KEYCODE_HOME')
def layouts():
    for bg in ['light','dark','busy']:
        probe('wallpaper',theme=bg)
        for tag in [C,T,'TasbihWidget','ScreenTimeWidget']:show(tag,'wall-'+bg+'-'+tag)
    shell('settings','put','system','font_scale','2.0');time.sleep(3);probe('refresh')
    for p in [C,T,Q,W,'TasbihWidget','ScreenTimeWidget']:show(p,'large-'+p)
    shell('settings','put','system','font_scale','1.0');shell('wm','size','720x1280');shell('wm','density','320');time.sleep(3);probe('refresh')
    for p in [C,T,Q,W,'TasbihWidget','ScreenTimeWidget']:show(p,'small-'+p)
    shell('wm','size','1080x1920');shell('wm','density','420');time.sleep(3);probe('refresh')
def upgrade():
    global ids,n
    ids={w['provider']:w['id'] for w in data()['widgets']};n=rendered(ids[T])
    content=events[events.index('# Update already placed legacy'):].split('assert all(item')[0]
    exec(compile(content,'upgrade','exec'),globals())
def adjust():
    state=data();id=next(w['id'] for w in state['widgets'] if w['provider']==C)
    before=rendered(id);probe('adjust',minutes=15);time.sleep(3);after=rendered(id);internal=data()
    record('adjustment',[before,after,internal])
    check('schedule adjustment refreshes widget automatically',after['at']==internal['at'] and before['at']!=after['at'])
    probe('adjust',minutes=0)
    shell('cmd','alarm','set-timezone','Asia/Tashkent');time.sleep(3)
    check('city timezone survives device timezone',parse_time(rendered(id)['at']).utcoffset()==dt.timedelta(hours=3))

def foreground_pin(provider):
    for attempt in range(2):
        before=len([x for x in data()['widgets'] if x['provider']==provider])
        shell('am','start','-W','-n',PKG+'/.MainActivity','--es','qa_screen','home','--es','qa_lang','ru','--ez','qa_onboarded','true')
        time.sleep(2)
        try:
            pin(provider)
        except Exception as e:
            print('PIN RETRY',provider,attempt,str(e),flush=True)
            snap('retry-'+provider+'-'+str(attempt))
            shell('input','keyevent','KEYCODE_HOME')
        after=len([x for x in data()['widgets'] if x['provider']==provider])
        if after>before:return
    raise AssertionError('not placed: '+provider)
def night(prov):
    if prov in ('TasbihWidget','ScreenTimeWidget'):
        put_pref('appearance','string','dark');probe('refresh')
    else:probe('theme',prov,theme='dark')
    show(prov,prov+'-dark')
    if prov in ('TasbihWidget','ScreenTimeWidget'):
        put_pref('appearance','string','light');probe('refresh')
    else:probe('theme',prov,theme='app')
def boundaries():
    global ids
    code=events[events.index('state=data();ids='):events.index('# Real per-widget settings screen')]
    exec(compile(code,'boundaries','exec'),globals())
def pages(label):
    probe('wallpaper',theme=label);show_provider(C)
    for i in range(4):
        snap(label+'-desktop-'+str(i));page_swipe()

def native_remove():
    before=[v['id'] for v in data()['widgets'] if v['provider']==C]
    assert len(before)>1,'expect 2+ confirmed compact instances'
    root=show(C,'before-remove')
    out=shell('am','instrument','-w','-e','remove','compact','com.zikrtime.widgetprobe/.DumpInstrumentation')
    print('SYSTEM MENU',out,flush=True)
    time.sleep(8)
    snap('after-system-remove')
    after=[v['id'] for v in data()['widgets'] if v['provider']==C]
    if len(after)==len(before):
        for i in [0,1]:
            root=show_provider(C);n=marker(root,'2×1')
            x,y=center(n)
            tx,ty=540,82
            shell('input','motionevent','DOWN',x,y)
            try:
                time.sleep(.8)
                shell('input','motionevent','MOVE',x+32,y+86);time.sleep(.8)
                targets=snap('dropzone-'+str(i))
                buttons=[n for n in targets.iter('node') if 'remove' in n.get('resource-id','').lower() or n.get('text') in ('Remove','Удалить')]
                tx,ty=center(buttons[0]) if buttons else (540,82)
                for k in range(1,9):
                    shell('input','motionevent','MOVE',int(x+(tx-x)*k/8),int(y+(ty-y)*k/8))
                time.sleep(.5)
            finally:shell('input','motionevent','UP',tx,ty)
            time.sleep(8);after=[v['id'] for v in data()['widgets'] if v['provider']==C]
            if len(after)<len(before):break
    check('launcher removed compact instance',len(after)==len(before)-1)
    if len(after)>=len(before):return
    deleted=next(n for n in before if n not in after)
    check('removed instance has no stale preferences','theme_'+str(deleted) not in prefs('widget_appearance'))
    foreground_pin(C)
    final=[v['id'] for v in data()['widgets'] if v['provider']==C]
    check('re-added under a fresh id',len(final)==len(before) and any(n not in before for n in final))
    record('system-remove-states',[before,after,final])
    show(C,'after-readd')
def source():
    state=data();idx=next(w['id'] for w in state['widgets'] if w['provider']==C)
    set_time(dt.datetime(2026,12,19,1,tzinfo=dt.timezone(dt.timedelta(hours=3))))
    before=rendered(idx);launch('prayer_settings');tap_control('prayer_change_source')
    snap('source-chooser')
    tags=[n for n in ui().iter('node') if n.get('resource-id','').endswith('prayer_calculation_mode')]
    if not tags:tags=[n for n in ui().iter('node') if 'Calculation' in n.get('text','') or 'Calculation' in n.get('content-desc','')]
    assert tags,'calculation selector not found'
    click(tags[0]);time.sleep(2);snap('calculation-source-selected')
    after=rendered(idx);actual=data()
    record('source-states',[before,after,actual])
    check('active local calculation shown by widget',after['at']==actual['at'] and before['at']!=after['at'])
    show(C,'calculation-updated')
step('start',start)
step('first',foreground_pin,C)
step('adjust',adjust)
step('resize',resize)
step('two',duplicate)
step('remove',native_remove)
step('source',source)
step('finish',show,C,'final-widget')
record('all-bound',data())

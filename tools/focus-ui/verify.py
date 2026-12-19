from pathlib import Path
import json,re,subprocess,sys,time,traceback,xml.etree.ElementTree as ET,zipfile,hashlib,datetime
P='com.zikrtime.app'
APPS=['dev.zikraudit.'+s for s in ('blue','green','control')]
A,B,C=APPS
out=Path('evidence')
out.mkdir(exist_ok=True)
version=int(sys.argv[1])
mode=sys.argv[2]
assert mode in ('overlay','a11y')
t0=time.monotonic()
e=[]
W=1080
H=2340
with zipfile.ZipFile("target.apk") as apk: bank=json.loads(apk.read('assets/quiz/ru.json'))['questions']
def adb(*args,timeout=40):
 return subprocess.check_output(['adb',*map(str,args)],timeout=timeout)
def shell(*args):return adb('shell',*args).decode().strip()
def event(action,**data):
 entry=dict(t=round(time.monotonic()-t0,2),action=action,**data)
 e.append(entry);print('FOCUS '+json.dumps(entry,ensure_ascii=False),flush=True)
 (out/'events.json').write_text(json.dumps(e,ensure_ascii=False,indent=2))
def screen(name,tree=None):
 (out/(name+'.png')).write_bytes(adb('exec-out','screencap','-p'))
 if tree is not None:ET.ElementTree(tree).write(out/(name+'.xml'),encoding='UTF-8')
 event('screen',name=name)
def texts(tree):
 return [s for node in tree.iter('node') for s in [node.get('text') or node.get('content-desc') or node.get('resource-id')] if s]
def ui():
 time.sleep(.65)
 for i in range(4):
  try:
   data=adb('exec-out','uiautomator','dump','/dev/tty',timeout=15)
   return ET.fromstring(data[data.index(b'<?xml'):data.index(b'</hierarchy>')+12])
  except Exception:time.sleep(.35)
 raise RuntimeError('UI hierarchy not ready')
def bounds(n):return [int(y) for y in re.findall(r'-?\d+',n.get('bounds'))]
def node(tree,key):
 for n in tree.iter('node'):
  x,y,b,d=bounds(n)
  if min(W,b)<=max(0,x) or min(H,d)<=max(0,y):continue
  if key=='Грозный' and n.get('class')=='android.widget.EditText':continue
  if key in (n.get('resource-id'),n.get('text'),n.get('content-desc'),n.get('class')):return n
  if key.startswith('~') and re.search(key[1:],(n.get('text') or '')+' '+(n.get('content-desc') or ''),re.I):return n
 return None
def swipe(up=True):
 start,end=(.70,.30) if up else (.30,.70)
 shell('input','swipe',W//2,int(H*start),W//2,int(H*end),470)
def find(key,scroll=0,attempt=2):
 for i in range(attempt+abs(scroll)):
  tree=ui();n=node(tree,key)
  if n is not None:return tree,n
  if i>=attempt-1 and scroll:swipe(scroll>0)
 raise RuntimeError(str((key,texts(tree)[:30])))
def see(name,key):
 tree,_=find(key,0,3);screen(name,tree)
 return tree
def click(n,key):
 x,y,b,d=bounds(n);tx=(max(0,x)+min(W,b))//2;ty=(max(0,y)+min(H,d))//2
 shell('input','tap',tx,ty);event('tap',key=key,x=tx,y=ty)
def tap(key,scroll=0,attempt=2):
 tree,n=find(key,scroll,attempt)
 click(n,key)
def back():shell('input','keyevent','4');time.sleep(.4)
def fg():
 for i in range(8):
  s=shell('dumpsys','window','windows')
  line=next((l.strip() for l in s.splitlines() if 'mCurrentFocus=' in l),'') or next((l.strip() for l in shell('dumpsys','window').splitlines() if 'mCurrentFocus=' in l),'')
  if line and 'mCurrentFocus=null' not in line:return line
  time.sleep(.2)
 return line
def start(pkg):
 if pkg==P:args=['-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER','-n',P+'/.MainActivity']
 else:args=['-n',pkg+'/android.app.Activity']
 shell('am','start','-W',*args);event('start',pkg=pkg,window=fg())
def permission(op,mode):
 shell('cmd','appops','set',P,op,mode)
 event('permission',op=op,mode=mode,actual=shell('cmd','appops','get',P,op)[:160])
def service_report(label):
 dump=shell('dumpsys','accessibility')
 (out/(label+'-services.txt')).write_text(dump)
 svc=[' '.join(l.split())[:260] for l in dump.splitlines() if 'BlockerService' in l]
 event('connected',label=label,status=svc[:4],window=fg())
def section(label):
 start(P)
 time.sleep(3)
 raw=ui()
 if node(raw,'focus_test_toggle') is not None or node(raw,'Маркер перемещения') is not None:
  back();time.sleep(1.2)
 raw=ui()
 if node(raw,'focus_choose_apps') is None:
  tap('Лимиты',attempt=4)
 time.sleep(3.0)
 service_report(label+'-before')
 screen(label+'-before-dump')
 raw,_=find('focus_choose_apps',-3)
 screen(label+'-during-dump',raw)
 event('status',label=label,visible=texts(raw)[:28])
 time.sleep(4)
 service_report(label+'-after')
 screen(label+'-after-dump')
 return raw
def waitwin(key,seconds=13):
 until=time.monotonic()+seconds
 while time.monotonic()<until:
  w=fg()
  if key in w:
   event('foreground',expected=key,actual=w);return
  time.sleep(.55)
 raise RuntimeError((key,w))
def basic():
 shell('wm','size',str(W)+'x'+str(H));shell('wm','density',360)
 shell('settings','put','system','time_12_24','24')
 shell('settings','put','system','accelerometer_rotation',0)
 shell('settings','put','system','user_rotation',0)
 shell('settings','put','system','screen_off_timeout',1800000)
 shell('svc','power','stayon','true')
 shell('cmd','locale','set-app-locales',P,'--user','0','--locales','ru')
 shell('svc','wifi','disable');shell('svc','data','disable');shell('input','keyevent',82)
 event('device',version=version,sha256=hashlib.sha256(Path('target.apk').read_bytes()).hexdigest(),api=shell('getprop','ro.build.version.sdk'),clock=shell('date'),zone=shell('getprop','persist.sys.timezone'),installed=shell('pm','list','packages','-3')[:600])
 for p in (A,B,C):
  start(p);time.sleep(.5);waitwin(p)
 start(P)
 tap('onboarding_next',attempt=5);tap('onboarding_next');tap('android.widget.EditText',4)
 shell('input','text','Grozny');time.sleep(.8);back()
 tap('Грозный',5);tap('onboarding_next');tap('onboarding_next');tap('guide_skip')
 tap('Лимиты',attempt=4);see('01-no-usage','focus_choose_apps')
 tap('focus_choose_apps',2)
 for pkg in (A,B):tap('focus_app_'+pkg,4)
 t,_=find('focus_app_'+C,3)
 youtube=node(t,'focus_app_com.google.android.youtube')
 if youtube is not None and youtube.get('checked')=='true':click(youtube,'untick-default-youtube');t=ui()
 screen('02-two-selected',t)
 assert not any(node(t,'focus_app_'+k) is not None for k in ('android','com.android.settings',P))
 back()
 tap('focus_settings_open',4)
 t,slider=find('android.widget.SeekBar',3)
 x,y,b,d=bounds(slider)
 for pos in (x+5,x+15,x+2):
  shell('input','tap',pos,(y+d)//2)
  time.sleep(.5)
  t=ui()
  if any(re.match(r'^10\s*мин',s) for s in texts(t)):break
  shell('input','swipe',x+int(.13*(b-x)),(y+d)//2,max(0,x-45),(y+d)//2,700)
  t=ui()
  if any(re.match(r'^10\s*мин',s) for s in texts(t)):break
 event('limit-controls',texts=texts(t)[:20],slider=slider.attrib);screen('03-minimum',t)
 assert any(re.match(r'^10\s*мин',s) for s in texts(t)),texts(t)
 back()
 tap('~Ограничивать время',5)
 t=ui();screen('04-unavailable',t)
 event('missing-permissions',labels=texts(t)[:25])
 if mode=='overlay':native()
 else:
  permission('GET_USAGE_STATS','allow')
  permission('SYSTEM_ALERT_WINDOW','allow')
  shell('input','keyevent',3)
  section('05-enabled')
def grant(op):
 t,row=find('permission_grant',7)
 x,y,b,d=bounds(row)
 if d-y<45 or y>H*.88:
  shell('input','swipe',W//2,int(H*.7),W//2,int(H*.46),510)
  t,row=find('permission_grant',3)
 screen('native-'+op+'-explanation',t)
 click(row,op+'-open-settings')
 waitwin('com.android.settings')
 t=ui();screen('native-'+op+'-start',t);event('android-settings',op=op,texts=texts(t)[:32],window=fg())
 if node(t,'android.widget.Switch') is None or any('Activity' in v and 'Settings$' in v for v in [fg()]):
  t,app=find('~^(Зикр[- ]?тайм|Zikr[ -]?Time)',13)
  assert app.get('package')=='com.android.settings' and 'settings' in fg(),app.attrib
  screen('native-'+op+'-listing',t)
  click(app,op+'-choose-app')
  time.sleep(2)
 t=ui();screen('native-'+op+'-details',t)
 event('android-settings-detail',op=op,texts=texts(t)[:20],window=fg())
 assert any(re.match('^(Зикр[- ]?тайм|Zikr[ -]?Time)',s,re.I) for s in texts(t)),texts(t)
 switches=[n for n in t.iter('node') if n.get('package')=='com.android.settings' and n.get('checkable')=='true' and n.get('enabled')=='true' and n.get('checked')=='false']
 assert len(switches)==1,[n.attrib for n in switches]
 click(switches[0],op+'-toggle')
 time.sleep(1.5)
 t=ui();screen('native-'+op+'-result',t)
 after=shell('cmd','appops','get',P,op)
 event('user-grant',op=op,verified=after)
 assert 'allow' in after,after
 for i in range(5):
  if P in fg():break
  assert 'com.android.settings' in fg()
  back();time.sleep(.7)
 waitwin(P)
 t=ui();screen('native-'+op+'-return',t)
def native():
 t=ui()
 if node(t,'permission_grant') is None:tap('focus_setup',-5)
 grant('GET_USAGE_STATS')
 grant('SYSTEM_ALERT_WINDOW')
 tap('focus_permissions_done',8)
 section('05-enabled')
def demo():
 tap('focus_settings_open',4)
 tap(r'~Проверить \(1 минут',11)
 start(B);waitwin('BlockActivity')
 t=ui();screen('06-demo',t);event('demo-controls',texts=texts(t)[:14])
 assert node(t,'Я совершил намаз') is None
 tap('Готово')
 time.sleep(.8)
 start(C);time.sleep(4.5);waitwin(C);screen('07-unselected')
 start(A);time.sleep(5)
 w=fg();event('after-test',actual=w)
 assert A in w,w
 shell('am','start','-a','android.settings.SETTINGS')
 time.sleep(4);waitwin('com.android.settings')


def only_a11y():
 target=P+'/.screentime.BlockerService'
 prior=shell('settings','get','secure','enabled_accessibility_services')
 assert prior in ('null','',target),prior
 shell('settings','put','secure','enabled_accessibility_services',target)
 shell('settings','put','secure','accessibility_enabled','1')
 time.sleep(4)
 state=shell('dumpsys','accessibility')
 assert 'BlockerService' in state
 event('accessibility-enabled',state=[v.strip()[:360] for v in state.splitlines() if 'BlockerService' in v][:6])
 permission('SYSTEM_ALERT_WINDOW','ignore')
 t=section('07-settings-restored')
 if not any('Fixture blue' in z and 'Fixture green' in z for z in texts(t)):find('~Fixture blue.*Fixture green',3)
 event('a11y-no-overlay',permission=shell('cmd','appops','get',P,'SYSTEM_ALERT_WINDOW'),service=shell('settings','get','secure','enabled_accessibility_services'))
 assert 'ignore' in shell('cmd','appops','get',P,'SYSTEM_ALERT_WINDOW')
 assert 'BlockerService' in shell('settings','get','secure','enabled_accessibility_services')

def run():
 basic()
 demo()
 if mode=='a11y':
  only_a11y()
  for i in range(2):
   time.sleep(3)
   service_report('probe-'+str(i)+'-before')
   screen('probe-'+str(i)+'-before')
   p=subprocess.Popen(['adb','exec-out','uiautomator','dump','/dev/tty'],stdout=subprocess.PIPE)
   time.sleep(1.2)
   service_report('probe-'+str(i)+'-during')
   screen('probe-'+str(i)+'-during')
   xml=p.communicate(timeout=10)[0]
   (out/('probe-'+str(i)+'.xml')).write_bytes(xml)
   time.sleep(3)
   service_report('probe-'+str(i)+'-after')
   screen('probe-'+str(i)+'-after')
 else:
  section('service-visual')
  tap('focus_permissions_open',5) if node(ui(),'focus_permissions_open') is not None else tap('focus_settings_open',4)
  if node(ui(),'focus_accessibility_disclosure') is None:tap('focus_permissions_open',4)
  tap('focus_accessibility_disclosure',6)
  t=ui();screen('disclosure',t);event('disclosure',labels=texts(t)[:12])
  assert 'BlockerService' not in shell('settings','get','secure','enabled_accessibility_services')
  back()
  assert 'BlockerService' not in shell('settings','get','secure','enabled_accessibility_services')
 event('complete',tested=mode)
try:run()
except BaseException:
 traceback.print_exc()
 try:
  t=ui();screen('failure',t);event('failed',window=fg(),texts=texts(t)[:33])

 except BaseException:traceback.print_exc()
 sys.exit(1)
finally:
 for name,args in {'crashes':['logcat','-b','crash','-d'],'services':['dumpsys','activity','services',P],'memory':['dumpsys','meminfo',P],'frames':['dumpsys','gfxinfo',P],'usage':['dumpsys','usagestats']}.items():
  try:(out/(name+'.txt')).write_bytes(adb('shell',*args))
  except Exception:pass

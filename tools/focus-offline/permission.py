from pathlib import Path
import json,re,subprocess,sys,time,traceback,xml.etree.ElementTree as ET,zipfile,hashlib,datetime
P='com.zikrtime.app'
APPS=['dev.zikraudit.'+s for s in ('blue','green','control')]
A,B,C=APPS
out=Path('evidence')
out.mkdir(exist_ok=True)
version=int(sys.argv[1])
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
def start(pkg,focus=False):
 if pkg==P:args=['-n',P+'/.MainActivity']+(['--ez','open_focus','true'] if focus else [])
 else:args=['-n',pkg+'/android.app.Activity']
 shell('am','start','-W',*args);event('start',pkg=pkg,window=fg())
def permission(op,mode):
 shell('cmd','appops','set',P,op,mode)
 event('permission',op=op,mode=mode,actual=shell('cmd','appops','get',P,op)[:160])
def prefs():
 root=ET.fromstring(adb('exec-out','run-as',P,'cat','shared_prefs/zikrtime.xml'))
 return {n.get('name'):(n.get('value') or ([m.text for m in n] if n.tag=='set' else n.text)) for n in root}
def showprefs(stage):
 if version==57:return
 d=prefs()
 event('settings',step=stage,state={k:v for k,v in d.items() if k in ['packages','limit','blocking','test_lock_until','apps_init','total_correct','total_answered','prayer_lock'] or k.startswith(('prayed_','lockoff_','bonus_','journal_'))})
def waitwin(key,seconds=13):
 until=time.monotonic()+seconds
 while time.monotonic()<until:
  w=fg()
  if key in w:
   event('foreground',expected=key,actual=w);return
  time.sleep(.55)
 raise RuntimeError((key,w))
from zoneinfo import ZoneInfo
from datetime import datetime as DateTime,timezone,timedelta
def clock():
 return DateTime.fromtimestamp(int(shell('date','+%s')),tz=timezone.utc)
def profile(phase,slot=0,limit=1,bonus=0,demo=0):
 # The only profile being modified is the disposable one in the debuggable CI build.
 shell('am','force-stop',P)
 shell('cmd','locale','set-app-locales',P,'--user','0','--locales','ru')
 shell('run-as',P,'mkdir','-p','shared_prefs')
 now=clock()
 xml=ET.Element('map')
 def entry(name,value):
  if isinstance(value,str): ET.SubElement(xml,'string',name=name).text=value
  elif isinstance(value,list):
   r=ET.SubElement(xml,'set',name=name)
   for s in value:ET.SubElement(r,'string').text=s
  else:
   kind='boolean' if type(value)==bool else 'float' if type(value)==float else 'long' if name=='test_lock_until' else 'int'
   ET.SubElement(xml,kind,name=name,value=str(value).lower())
 settings=dict(onboarded=True,guide_dismissed_v1=True,apps_init=True,language='ru',packages=[A,B],blocking=True,limit=limit,prayer_lock=phase=='prayer',prayer_lock_min=5,learning_level_v1='1',online_times=False,city_id='grozny',city='Грозный',lat=43.3178,lon=45.6949)
 if bonus:settings['bonus_'+shell('date','+%F')]=bonus
 if demo:settings['test_lock_until']=int(now.timestamp()+demo)*1000
 if phase=='prayer':
  selected=[]
  with zipfile.ZipFile("target.apk") as apk:
   data=[apk.read(name).decode().splitlines() for name in apk.namelist() if name.startswith('assets/prayer/') and name.endswith('.tsv') and name.count('/')==2]
   cities={x[0]:x for x in [r.split('\t') for r in apk.read('assets/cities_ru_regions.tsv').decode().splitlines()] if len(x)>5}
  cities['new_york']=['new_york','',40.7128,-74.006,'America/New_York','Нью-Йорк']
  for table in data:
   for row in table:
    z=row.split('\t')
    if len(z)!=8 or z[0] not in cities:continue
    city=cities[z[0]]
    if z[1]!=(now.astimezone(ZoneInfo(city[4])).date().isoformat()):continue
    for i,k in enumerate(['FAJR',None,'DHUHR','ASR','MAGHRIB','ISHA']):
     if k is None:continue
     original=DateTime.fromisoformat(z[1]+'T'+z[i+2]).replace(tzinfo=ZoneInfo(city[4]))
     delta=round(((now+timedelta(seconds=slot))-original).total_seconds()/60)
     if abs(delta)<=30:selected.append([abs(delta),z[0],k,delta,city,original])
  assert selected,now
  _,id,k,delta,city,original=min(selected)
  settings.update(city_id=id,city=city[5],lat=float(city[2]),lon=float(city[3]))
  settings['adj2_city_'+id+'_'+k]=delta
  event('prayer-case',city=id,prayer=k,now=str(now),source=str(original),offset=delta,start=str(original+timedelta(minutes=delta)))
 for name,value in settings.items():entry(name,value)
 payload=ET.tostring(xml,encoding='utf-8')
 subprocess.run(['adb','shell','-T','run-as',P,'tee','shared_prefs/zikrtime.xml'],input=payload,stdout=subprocess.DEVNULL,check=True)
 event('test-fixture',phase=phase,limit=limit,bonus=bonus,demo=demo)
 start(P,True);time.sleep(3.5)
 showprefs(phase)
 if phase=='prayer':return (original+timedelta(minutes=delta+5)).timestamp()
def init():
 shell('wm','size',str(W)+'x'+str(H));shell('wm','density',360)
 shell('settings','put','system','time_12_24','24')
 shell('settings','put','system','accelerometer_rotation',0)
 shell('settings','put','system','user_rotation',0)
 shell('svc','power','stayon','true')
 shell('svc','wifi','disable');shell('svc','data','disable');shell('input','keyevent',82)
 permission('GET_USAGE_STATS','allow');permission('SYSTEM_ALERT_WINDOW','allow')
 event('device',version=version,sha256=hashlib.sha256(Path('target.apk').read_bytes()).hexdigest(),api=shell('getprop','ro.build.version.sdk'),clock=shell('date'),zone=shell('getprop','persist.sys.timezone'))

def rapid():
 profile('limit')
 series=[]
 for k in (A,B,C,A,C,B,C,A,B,A,C,B):
  t=clock()
  start(k);time.sleep(.35)
  series.append([k,(clock()-t).total_seconds()])
  assert k in fg()
 event('quick-switches',series=series)
 shell('input','keyevent',3);time.sleep(4)
 event('home',window=fg())
 start(A);waitwin('BlockActivity',80)
 see('01-block','Лимит на сегодня исчерпан')
 tap('Закрыть')
 time.sleep(2);w=fg()
 event('close-to-home',window=w)
 assert 'Launcher' in w or 'launcher' in w
 start(B);waitwin('BlockActivity');back()
 time.sleep(2);w=fg();event('back-to-home',window=w)
 assert 'Launcher' in w or 'launcher' in w
def prayer_duration():
 end=profile('prayer',-215)
 start(B);waitwin('BlockActivity');t=see('02-prayer','Я совершил намаз')
 event('waiting-for-expiry',texts=texts(t),secondsLeft=end-clock().timestamp())
 assert any('UTC' in v for v in texts(t))
 while end-clock().timestamp()>6:
  time.sleep(3)
  assert 'BlockActivity' in fg()
 while True:
  window=fg();t=ui()
  delta=clock().timestamp()-end
  event('near-expiry',expectedVsActualSeconds=delta,window=window,labels=texts(t)[:12])
  if node(t,'Лимит на сегодня исчерпан') is not None:
   screen('03-timeout-limit',t)
   assert 0<=delta<12
   break
  assert delta<12
 showprefs('timeout')
 assert not any(k.startswith(('prayed_', 'lockoff_')) for k in prefs())
 back()
def change_city():
 profile('prayer',-95,bonus=10)
 start(B);waitwin('BlockActivity');t=see('04-prayer-bonus','Я совершил намаз')
 event('prior-city',city=prefs().get('city_id'),labels=texts(t))
 back()
 shell('am','start','-W','-n',P+'/.MainActivity','--es','open','city')
 t,edit=find('android.widget.EditText',4,4);screen('05-change-city',t)
 click(edit,'city-search');shell('input','text','Grozny');time.sleep(1);back()
 tap('Грозный',5);time.sleep(2)
 t=ui();screen('06-city-done',t)
 event('changed-city',city=prefs().get('city_id'),labels=texts(t)[:16])
 assert prefs()['city_id']=='grozny'
 start(B);time.sleep(8);waitwin(B);screen('07-city-released')
 assert sum(int(v) for k,v in prefs().items() if k.startswith('bonus_'))==10
 assert not any(k.startswith(('prayed_', 'lockoff_')) for k in prefs())
def permission_paths():
 profile('limit')
 start(A);waitwin('BlockActivity');back()
 permission('SYSTEM_ALERT_WINDOW','ignore')
 start(P,True);time.sleep(2)
 t=see('08-overlay-revoked','focus_permissions_open')
 assert node(t,'Нужны разрешения телефона') is not None
 event('overlay-revoked',texts=texts(t)[:22])
 start(A);time.sleep(6);waitwin(A)
 permission('SYSTEM_ALERT_WINDOW','allow')
 shell('input','keyevent',3);start(P,True);time.sleep(2)
 start(B);waitwin('BlockActivity');see('09-overlay-back','Лимит на сегодня исчерпан')
 shell('am','start','-W','-a','android.settings.SETTINGS')
 time.sleep(4);waitwin('com.android.settings')
 screen('10-settings')
 # System setting on a disposable Android 35 AVD. All activities are synthetic and offline.
 permission('SYSTEM_ALERT_WINDOW','ignore')
 target=P+'/.screentime.BlockerService'
 prior=shell('settings','get','secure','enabled_accessibility_services')
 assert prior in ('null','',target),prior
 shell('settings','put','secure','enabled_accessibility_services',target)
 shell('settings','put','secure','accessibility_enabled','1')
 time.sleep(4);start(P,True);time.sleep(3)
 state=shell('dumpsys','accessibility')
 (out/'a11y-state.txt').write_text(state)
 event('accessibility',state=[v.strip()[:360] for v in state.splitlines() if 'BlockerService' in v][:6])
 start(A);waitwin('BlockActivity')
 t=see('11-accessibility','Лимит на сегодня исчерпан')
 event('a11y-only',visible=texts(t)[:12])
 back();start(B);waitwin('BlockActivity');see('11b-accessibility-again','Лимит на сегодня исчерпан')
 back();start(C);time.sleep(5);waitwin(C)
 shell('settings','delete','secure','enabled_accessibility_services')
 shell('settings','put','secure','accessibility_enabled','0')
 time.sleep(3);start(B);time.sleep(5);waitwin(B)
 event('accessibility-revoked')
def run():
 init()
 errors=[]
 for scenario in (rapid,permission_paths):
  try:
   scenario();event('passed',name=scenario.__name__)
  except Exception as x:
   traceback.print_exc();errors.append(scenario.__name__)
   t=ui();screen('failure-'+scenario.__name__,t)
   event('scenario-failed',name=scenario.__name__,reason=str(x)[:500],visible=texts(t)[:17])
   shell('input','keyevent',3)
 assert not errors,errors
 event('complete')
try:run()
except BaseException:
 traceback.print_exc()
 try:
  t=ui();screen('failure',t);event('failed',window=fg(),texts=texts(t)[:33])
  showprefs('failed')
 except BaseException:traceback.print_exc()
 sys.exit(1)
finally:
 for name,args in {'crashes':['logcat','-b','crash','-d'],'services':['dumpsys','activity','services',P],'memory':['dumpsys','meminfo',P],'frames':['dumpsys','gfxinfo',P],'usage':['dumpsys','usagestats']}.items():
  try:(out/(name+'.txt')).write_bytes(adb('shell',*args))
  except Exception:pass

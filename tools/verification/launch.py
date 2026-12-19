"""Use only launcher, visible Android controls, back, rotation, swipes and IME. No test hooks."""
import subprocess,time,sys,xml.etree.ElementTree as ET,re,traceback,json,pathlib,os,signal
from pathlib import Path
P='com.zikrtime.app'
folder=Path('checks')
folder.mkdir(exist_ok=True)
ev=[]
row=''
def adb(*args,timeout=45):
 return subprocess.check_output(['adb',*map(str,args)],timeout=timeout)
def sh(*args):return adb('shell',*args).decode().strip()
def event(action,**extra):
 q=dict(action=action,elapsed=round(time.monotonic()-init,2),**extra)
 ev.append(q)
 print(json.dumps(q,ensure_ascii=False),flush=True)
 (folder/'actions.json').write_text(json.dumps(ev,ensure_ascii=False,indent=1))
def snap(name,tree=None):
 (folder/(name+'.png')).write_bytes(adb('exec-out','screencap','-p'))
 if tree is not None:ET.ElementTree(tree).write(folder/(name+'.xml'),encoding='UTF-8')
 event('capture',screen=name)
def ui():
 time.sleep(.48)
 for i in range(4):
  try:
   data=adb('exec-out','uiautomator','dump','/dev/tty',timeout=14)
   return ET.fromstring(data[data.index(b'<?xml'):data.index(b'</hierarchy>')+12])
  except Exception:time.sleep(.6)
 raise RuntimeError('UI hierarchy unavailable')
def rect(n):return [int(x) for x in re.findall(r'-?\d+',n.get('bounds',''))]
def node(tree,key):
 for n in tree.iter('node'):
  if key=='Грозный' and n.get('class')=='android.widget.EditText':continue
  if (key in (n.get('resource-id'),n.get('text'),n.get('content-desc')) or key.startswith('~') and re.search(key[1:],n.get('text','')+' '+n.get('content-desc',''),re.I) or key=='$field' and n.get('class')=='android.widget.EditText'):
   x,y,b,d=rect(n)
   if b>x and d>y and d>0 and y<H and b>0 and x<W:return n
 return None
def swipe(up=True):
 start,end=(.66,.35) if up else (.35,.66)
 sh('input','swipe',W//2,int(H*start),W//2,int(H*end),520)
def find(key,scroll=0,attempt=2):
 for i in range(attempt+abs(scroll)):
  tree=ui()
  n=node(tree,key)
  if n is not None:return tree,n
  if i>=attempt-1 and scroll:swipe(scroll>0)
 labels=[n.get('text') or n.get('resource-id') for n in tree.iter('node') if n.get('text') or n.get('resource-id')]
 raise RuntimeError(str((key,labels[:44])))
def click(n,key):
 x,y,b,d=rect(n);tx=(max(x,0)+min(b,W))//2;ty=(max(y,0)+min(d,H))//2
 if not (0<tx<W and 0<ty<H):raise ValueError((key,tx,ty))
 sh('input','tap',tx,ty);event('tap',key=key,x=tx,y=ty)
def tap(key,scroll=0,attempt=2):
 tree,n=find(key,scroll,attempt)
 click(n,key)
def see(name,key):
 tree,_=find(key,0,3)
 snap(name,tree)
 return tree
def back():sh('input','keyevent','4');event('back');time.sleep(.5)
def launcher():
 sh('input','keyevent',3);time.sleep(1.7)
 sh('input','swipe',W//2,int(H*.87),W//2,int(H*.13),490)
 time.sleep(1.3)
 try:
  tree,n=find('~^(Зикр[- ]?тайм|Zikr[ -]?Time)',4,2)
  snap('00-launcher',tree)
  if 'launcher' in n.get('package','') or 'nexuslauncher' in n.get('package',''):click(n,'launcher icon')
 except RuntimeError as err:event('launcher-list',diagnostic=str(err)[:160])
 time.sleep(2.6)
 if not any(n.get('package')==P for n in ui().iter('node')):
  event('launcher-fallback',actionName='android.intent.action.MAIN')
  sh('am','start','-W','-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER','-p',P)
def unlock():sh('input','keyevent',82)
def run():
 global W,H
 W,H=map(int,sys.argv[1].split('x'))
 sh('wm','size',sys.argv[1]);time.sleep(1);sh('wm','density',sys.argv[2]);time.sleep(2)
 W,H=map(int,re.findall(r'(\d+)x(\d+)',sh('wm','size'))[-1])
 sh('settings','put','system','font_scale',sys.argv[3])
 sh('cmd','uimode','night',sys.argv[4])
 sh('settings','put','system','time_12_24','24')
 sh('settings','put','system','accelerometer_rotation',0)
 sh('settings','put','system','user_rotation',0)
 if int(sh('getprop','ro.build.version.sdk'))>=33:sh('cmd','locale','set-app-locales',P,'--user','0','--locales','ru')
 for radio in ['wifi','data']:
  for retry in range(3):
   try:sh('svc',radio,'disable');break
   except subprocess.CalledProcessError:
    event('radio-change-retry',radio=radio)
    time.sleep(2)
 event('route',data=sh('ip','route')[:240])
 sh('cmd','connectivity','airplane-mode','enable')
 time.sleep(2)
 event('no-network',route=sh('ip','route')[:240],state=sh('settings','get','global','airplane_mode_on'))
 sh('settings','put','secure','location_mode',0)
 unlock();time.sleep(1.4)
 event('device',version=sh('getprop','ro.build.version.sdk'),size=sh('wm','size'),density=sh('wm','density'),font=sh('settings','get','system','font_scale'),dark=sys.argv[4],installed=[l.strip() for l in sh('dumpsys','package',P).splitlines() if 'versionCode=' in l or 'firstInstallTime=' in l][:3])
 launcher()
 see('01-welcome','onboarding_next')
 tap('onboarding_next')
 see('02-language','onboarding_step_1')
 if int(sh('getprop','ro.build.version.sdk'))<33:
  tap('~Русский',4)
  time.sleep(2.5)
  snap('02-russian',ui())
 tap('onboarding_next')
 see('03-city','onboarding_step_2')
 tap('$field',4)
 sh('input','text','Grozny')
 time.sleep(.75)
 snap('04-search',ui())
 sh('input','keyevent',4)
 tap('Грозный',5)
 see('05-selection','onboarding_step_3')
 tap('onboarding_next')
 see('06-permissions','onboarding_step_4')
 tap('onboarding_next')
 see('07-guide','guide_next');tap('guide_next');see('08-guide2','guide_back');tap('guide_back');tap('guide_skip')
 see('09-home','home_change_city')
 tree,n=find("prayer_notification_settings",7,1)
 if rect(n)[1]>.8*H:swipe()
 snap('10-times',ui())
 rec=subprocess.Popen(['adb','shell','screenrecord','--size','540x960','--time-limit','36','--bit-rate','2000000','/sdcard/prayer-check.mp4'])
 tap('prayer_notification_settings',3)
 if sys.argv[5]=='58':
  see('11-settings','city_schedule_card')
  tap('prayer_change_source',4)
  see('12-sources','prayer_regional_mode')
  tap('prayer_calculation_mode')
  see('13-methods','prayer_calculation_mode')
  tap('prayer_regional_mode',-4)
  back()
 else:
  see('11-settings','prayer_regional_mode')
 back()
 for _ in range(5):
  tree=ui()
  if node(tree,'home_change_city') is not None and node(tree,'home_quran_open') is not None:break
  swipe(False)
 snap('13-top',ui())
 tap('home_quran_listen',-3)
 see('13-audio','audio_screen')
 tap('audio_storage_open')
 snap('13-storage',ui())
 back()
 back()
 tap('home_quran_open',-7)
 see('14-quran','quran_index_list')
 tap('quran_surah_1',6)
 see('15-reader','quran_tools')
 tap('quran_fullscreen')
 top=ui()
 if node(top,'Got it') is not None and any('immersive_cling' in n.get('resource-id','') for n in top.iter('node')):
  click(node(top,'Got it'),'system immersive hint')
 see('16-full','quran_exit_fullscreen')
 tap('quran_exit_fullscreen')
 tap('quran_tools')
 snap('17-tools',ui())
 back()
 sh('am','force-stop',P)
 launcher()
 see('18-return','home_change_city')
 if int(sh('getprop','ro.build.version.sdk'))>=33:
  tap('Настройки',0,3)
  see('19-settings','settings_guide')
  for num,title in enumerate(['Рамадан','Закят','Личный прогресс','О приложении'],20):
   if title=='Личный прогресс':
    root,link=find('Настройки и история',-12,1)
   else:root,link=find(title,18,1)
   if rect(link)[1]>H*.80:
    swipe()
    root,link=find('Настройки и история' if title=='Личный прогресс' else title,-4,2)
   click(link,title)
   time.sleep(.8)
   s=ui()
   snap(str(num)+'-section',s)
   if node(s,'settings_guide') is not None or node(s,'Настройки') is not None:raise AssertionError(title)
   if title=='Личный прогресс':
    if node(s,'personal_progress_toggle') is None:raise AssertionError(title)
    snap('22-progress',ui())
    tap('personal_progress_toggle')
    snap('22-off',ui())
    tap('personal_progress_toggle')
    snap('22-on',ui())
   if title=='Закят':
    def put(tag,value):
     root,link=find('zakat_'+tag,13,1)
     if rect(link)[1]>H*.82:
      swipe()
      root,link=find('zakat_'+tag,-3,1)
     click(link,tag)
     time.sleep(.7)
     t,n=find('zakat_'+tag,0,2)
     if n.get('focused')!='true':raise AssertionError(('not focused',tag))
     if n.get('text',''):
      event('replace',field=tag,previous=n.get('text'))
      sh('input','keyevent',123)
      sh('input','keyevent',*([67]*len(n.get('text'))))
     sh('input','text',value)
     time.sleep(.5)
     sh('input','keyevent',4)
     time.sleep(.5)
    put('cash','8500.85')
    snap('21-input',ui())
    put('gold_price','100.01')
    snap('21-gold',ui())
    for i in range(10):
     t=ui()
     if node(t,'~212[,.]52') is not None:break
     swipe(False)
    snap('21-total',t)
    if node(t,'~212[,.]52') is None:raise AssertionError(('threshold total', [n.get('text') for n in t.iter('node') if n.get('text')][:25]))
    back()
    tap('Закят',6)
    see('21-persisted','~212[,.]52')
    put('cash','-1')
    s=ui()
    if node(s,'~Проверьте сумму') is None:raise AssertionError('invalid amount presented')
    snap('21-reject',s)
    put('cash','8500.85')
    see('21-restored','~212[,.]52')
   if title=='Рамадан':
    swipe();snap('20-iftar',ui())
   if title=='О приложении':
    swipe();swipe();snap('23-info',ui())
   back()
  if int(sh('getprop','ro.build.version.sdk'))==36:
   sh('settings','put','system','user_rotation',1)
   time.sleep(1.5)
   snap('24-horizontal',ui())
 rec.wait(timeout=45)
 adb("pull","/sdcard/prayer-check.mp4",str(folder/"prayer-check.mp4"))
 event('complete',ordinary=True)
init=time.monotonic()
try:
 run()
except Exception as e:
 traceback.print_exc()
 event('failure',why=str(e)[:1000])
 try:snap('failure',ui())
 except Exception:snap('failure')
 sys.exit(1)
finally:
 (folder/'frames.txt').write_text(sh('dumpsys','gfxinfo',P))
 (folder/'crashes.txt').write_text(sh('logcat','-b','crash','-d'))

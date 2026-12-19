"""Disposable AVD with real MapKit, no traffic to production, no camera or microphone."""
import os,traceback
from pathlib import Path
src=Path('tools/ci/clarity_journeys.py')
exec(compile(src.read_text().split('def label_at(')[0],str(src),'exec'))
profile=os.environ['SENSOR_PROFILE']
version=int(os.environ['VERSION_CODE'])
report={}
failures=[]
def texts(root):
 return [n.get('text') for n in root.iter('node') if n.get('text')]
def note(label,data):
 report[label]=data
 print('CHECK',label,json.dumps(data,ensure_ascii=False),flush=True)
 (OUT/'checks.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
def trial(label,func):
 try:note(label,func())
 except Exception as e:
  failures.append(label)
  (OUT/(label+'-err.txt')).write_text(traceback.format_exc())
  try:note(label,{'failed':str(e)[:250],'visible':texts(capture(label+'-unexpected'))[:15]})
  except Exception:note(label,{'failed':str(e)[:350]})
def profile_reset():
 shell('wm','size','1080x1920')
 shell('wm','density',DENSITY)
 shell('settings','put','system','font_scale','1.0')
 shell('settings','put','system','accelerometer_rotation',0)
 shell('settings','put','system','user_rotation',0)
 seed('dark')
legacy_seed=seed
def seed(theme):
 # Override only synthetic seed timestamps. Offline fixtures must be valid at the device time.
 legacy_seed(theme)
 root=prefs_tree()
 stamp=shell('date','+%s').strip()+'000'
 for node in root:
  if node.get('name') in ('places_at','reviews_at'):node.text=stamp
 write_tree(root)

def extra_seed():
 profile_reset()
 root=prefs_tree()
 for node in root:
  if node.get("name")=='places_json':
   data=json.loads(node.text)
   samples=json.loads(Path('shop-bot/places/berkat_yurt_verified_2026-11-07.json').read_text())['places']
   sample=[{k:p[k] for k in ('id','name','kind','lat','lon','address','source_details')} for p in samples]
   sample.append(dict(id='osmw1300587065',kind='mosque',lat=43.247785,lon=45.912997,name='Мескер-Эвлар доккха маьждиг',src='osm',source_url='https://www.openstreetmap.org/way/1300587065'))
   sample.append(dict(id='qa_room',kind='room',name='QA ROOM',lat=43.32,lon=45.84))
   sample.append(dict(id='qa_overlap',kind='room',name='QA SAME POSITION',lat=43.247785,lon=45.912997))
   sample.append(dict(id='qa_overlap',kind='room',name='QA REPEATED IDENTIFIER',lat=43.2,lon=45.8))
   data['places']=sample
   node.text=json.dumps(data,ensure_ascii=False)
 write_tree(root)

def synthetic_gps():
 import threading
 extra_seed()
 shell('cmd','location','set-location-enabled','true')
 shell('pm','grant',PKG,'android.permission.ACCESS_COARSE_LOCATION')
 shell('pm','grant',PKG,'android.permission.ACCESS_FINE_LOCATION')
 def feed():
  for i in range(20):
   if done.is_set():break
   adb('emu','geo','fix','45.912997','43.247785','0','8')
   time.sleep(.8)
 done=threading.Event()
 worker=threading.Thread(target=feed)
 worker.start()
 try:
  start('places')
  for n in range(8):
   root=ui()
   if find_control(root,russian('places_near_you'),'text') is not None:
    pos=camera(root)
    if abs(pos[0]-43.247785)<.001 and abs(pos[1]-45.912997)<.001:break
   time.sleep(.8)
  else:raise AssertionError(('Synthetic map did not settle',texts(root),camera(root)))
  capture('permission-accepted-position')
  assert find_control(root,russian('place_location_unavailable'),'text') is None
  assert abs(pos[2]-13.5)<.2,pos
  note('gps-initial',dict(camera=pos,expected=[43.247785,45.912997],city_before='Беркат-Юрт',selection_after=prefs()['city']))
  done.set()
  worker.join()
  shell('cmd','location','set-location-enabled','false')
  time.sleep(1)
  dialog=ui()
  if 'No location access' in texts(dialog):
   close=next(n for n in dialog.iter('node') if n.get('text')=='Close' and n.get('package')!=PKG)
   l,t,r,b=bounds(close)
   shell('input','tap',(l+r)//2,(t+b)//2)
   time.sleep(.8)
   assert 'No location access' not in texts(ui())
   note('location-dialog',dict(dismissed=True,enabled_again=False))
  assert shell('cmd','location','is-location-enabled').strip()=='false'
  tap_control(russian('places_where_am_i'),'content-desc')
  for i in range(8):
   retry=ui()
   if find_control(retry,russian('place_location_unavailable'),'text') is not None:break
   time.sleep(.8)
  time.sleep(1.5)
  state=capture('retry-off')
  center=camera(state)
  result=dict(fallback_message=find_control(state,russian('place_location_unavailable'),'text') is not None,still_near_person=find_control(state,russian('places_near_you'),'text') is not None,near_city=find_control(state,russian('places_near_city'),'text') is not None,camera=center,labels=texts(state))
  note('retry-result',result)
  assert result['fallback_message'],result
  valid=not result['still_near_person'] and result['near_city'] and abs(center[0]-43.32563)<.001 and abs(center[1]-45.82248)<.001 and abs(center[2]-11.5)<.2
  if profile=='after':
   assert valid,result
  return dict(city_fallback_correct=valid)
 finally:
  done.set()
  worker.join()
  shell('pm','revoke',PKG,'android.permission.ACCESS_FINE_LOCATION')
  shell('pm','revoke',PKG,'android.permission.ACCESS_COARSE_LOCATION')
def checks():
 adb('install','debug.apk')
 assert shell('getprop','ro.kernel.qemu').strip()=='1' and shell('run-as',PKG,'id').strip()
 shell('settings','put','global','http_proxy','127.0.0.1:9')
 shell('cmd','connectivity','airplane-mode','enable')
 shell('svc','wifi','disable')
 shell('svc','data','disable')
 assert shell('settings','get','global','airplane_mode_on').strip()=='1'
 assert shell('settings','get','global','wifi_on').strip()=='0'
 shell('cmd','locale','set-app-locales',PKG,'--user',0,'--locales','ru')
 summary=shell('dumpsys','package',PKG)
 assert 'versionCode='+str(version) in summary and 'android.permission.CAMERA' not in summary
 note('environment',dict(model=shell('getprop','ro.product.model').strip(),api=shell('getprop','ro.build.version.sdk').strip(),camera_permission=False,airplane=True,profile=profile,version=version))
 requested=summary.split('requested permissions:')[-1].split('install permissions:')[0]
 note('isolation',dict(internet_permission='android.permission.INTERNET' in requested))
 if profile=='diagnostic':
  assert 'android.permission.INTERNET' not in requested
  extra_seed()
  try:start('places')
  except AssertionError: pass
  time.sleep(3)
  crashes=adb('logcat','-d','-b','crash')
  lines=[line.split('AndroidRuntime: ')[-1][:190] for line in crashes.splitlines() if ('Exception' in line or 'Caused by' in line or 'FATAL EXCEPTION' in line or 'com.yandex.' in line or 'com.zikrtime.app.ui.YandexMap' in line)]
  import re
  note('diagnosis',dict(crashed=PKG in crashes,exceptions=[re.sub('[A-Fa-f0-9-]{15,}', '[omitted]',one) for one in lines[:12]]))
  return
 assert 'android.permission.INTERNET' in requested
 trial('gps-retry',synthetic_gps)
 crashes=adb('logcat','-d','-b','crash')
 if PKG in crashes:
  failures.append('app-crash')
  print('Crash types:',[s[:170] for s in crashes.splitlines() if 'Exception' in s][:3])
 note('failures',failures)
 assert not failures,failures
checks()

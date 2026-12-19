"""City picker on a disposable Android 15 emulator, apk without Internet permission."""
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
  print(traceback.format_exc(),flush=True)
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


import threading
def preferences():
 p=prefs()
 return {k:v for k,v in p.items() if k in ('city_id','city','lat','lon','online_times') or k.startswith('prayer_v1_') or k.startswith('manual_ot_zone_')}

def collect_city(label):
 for _ in range(13):
  root=ui()
  if find_control(root,'city_schedule_card') is not None or any('UTC' in t for t in texts(root)): break
  time.sleep(1)
 root=capture(label)
 values=preferences()
 result=dict(state=values,visible=texts(root))
 note(label,result)
 return result

def panel():
 profile_reset()
 shell('cmd','location','set-location-enabled','false')
 shell('pm','grant',PKG,'android.permission.ACCESS_COARSE_LOCATION')
 shell('pm','grant',PKG,'android.permission.ACCESS_FINE_LOCATION')
 start('city')
 tap_control(russian('city_locate'),'text')
 root=capture('permission-granted-city-gps-off')
 assert find_control(root,russian('city_locate_failed'),'text') is not None,texts(root)
 assert preferences()['city']=='Беркат-Юрт'
 return dict(old_selection_preserved=True)

def denied_city():
 profile_reset()
 shell('cmd','location','set-location-enabled','true')
 start('city')
 tap_control(russian('city_locate'),'text')
 root=ui()
 deny=next((n for n in root.iter('node') if n.get('resource-id','').endswith('/permission_deny_button')), None)
 assert deny is not None,texts(root)
 l,t,r,b=bounds(deny)
 shell('input','tap',(l+r)//2,(t+b)//2)
 root=capture('city-denied')
 assert find_control(root,russian('city_locate_denied'),'text') is not None,texts(root)
 assert preferences()['city']=='Беркат-Юрт'
 return dict(old_selection_preserved=True)

def choose_position(label,lat,lon,precise=True):
 shell('cmd','location','set-location-enabled','true')
 shell('pm','grant',PKG,'android.permission.ACCESS_COARSE_LOCATION')
 if precise:shell('pm','grant',PKG,'android.permission.ACCESS_FINE_LOCATION')
 event=threading.Event()
 def position():
  for i in range(65):
   if event.is_set():break
   adb('emu','geo','fix',str(lon),str(lat),'0','8')
   time.sleep(.8)
 t=threading.Thread(target=position)
 t.start()
 try:
  start('city')
  tap_control(russian('city_locate'),'text')
  result=collect_city(label)
  v=result['state']
  if precise:assert abs(float(v['lat'])-lat)<.00025 and abs(float(v['lon'])-lon)<.00025, v
  assert not v.get('city_id'),v
  return result
 finally:
  event.set()
  t.join()

def fresh_grozny():
 profile_reset()
 result=choose_position('grozny-first',43.3178,45.6949)
 assert result['state']['city']=='Грозный',result
 assert any('ДУМ ЧР' in t for t in result['visible']),result
 root=prefs_tree()
 # Two distinct existing locations, represented by the real storage keys.
 vals={'prayer_v1_gps_43.3178_45.6949_regional_prayers_preferred':'false',
       'prayer_v1_gps_43.3178_45.6949_method':'RUSSIA',
       'prayer_v1_city_grozny_regional_prayers_preferred':'true',
       'prayer_v1_city_gudermes_regional_prayers_preferred':'true'}
 for k,v in vals.items():
  for n in list(root):
   if n.get('name')==k:root.remove(n)
  ET.SubElement(root,'string',name=k).text=v
 write_tree(root)
 repeat=choose_position('grozny-again',43.3178,45.6949)
 assert all(repeat['state'].get(k)==v for k,v in vals.items()),repeat
 assert any('расчёт' in t.lower() and 'Грозный' in t for t in repeat['visible']),repeat
 allowed=repeat['state']
 start('prayer_settings')
 screen=capture('grozny-reopened')
 after=preferences()
 assert after==allowed and any('расчёт' in t.lower() and 'Грозный' in t for t in texts(screen)),(after,texts(screen))
 return dict(default_publisher=True,explicit_calculation_persisted=True,catalog_preferences_preserved=True)

def village():
 profile_reset()
 root=prefs_tree()
 vals={'prayer_v1_gps_43.3178_45.6949_regional_prayers_preferred':'false',
       'prayer_v1_city_grozny_regional_prayers_preferred':'true'}
 for k,v in vals.items():ET.SubElement(root,'string',name=k).text=v
 write_tree(root)
 result=choose_position('berkat-neighbor',43.32563,45.82248)
 assert result['state']['city']!='Грозный'
 # A nearby-city suggestion is allowed. Only an automatically selected source is forbidden.
 assert any('расчёт по координатам' in t.lower() for t in result['visible']),result
 assert not result['state'].get('city_id'),result
 assert all(result['state'].get(k)==v for k,v in vals.items()),result
 tap_control('gps_use_nearby_zone')
 time.sleep(1.2)
 confirm=collect_city('village-confirmed')
 assert not confirm['state'].get('city_id') and confirm['state']['city']==result['state']['city']
 assert confirm['state']['lat']==result['state']['lat'] and confirm['state']['lon']==result['state']['lon']
 assert any('UTC+03:00' in v for v in confirm['visible'])
 assert all('ДУМ ЧР' not in v for v in confirm['visible'])
 assert any('расчёт по координатам' in t.lower() for t in confirm['visible'])
 again=start('prayer_settings')
 assert any('UTC+03:00' in t for t in texts(again))
 tap_control('gps_zone_reset')
 time.sleep(1.2)
 end=collect_city('village-reset')
 assert not any(v for k,v in end['state'].items() if k.startswith('manual_ot_zone_')),end
 return dict(nearby_village_not_overridden=True,previous_choices_preserved=True,timezone_without_city=True,reset=True)

def gudermes():
 profile_reset()
 result=choose_position('gudermes-first',43.3519,46.1003)
 assert result['state']['city']=='Гудермес',result
 assert not any('Грозный' in t for t in result['visible']),result
 return dict(right_city=True)
def coarse():
 profile_reset()
 result=choose_position('grozny-coarse',43.3178,45.6949,precise=False)
 values=result['state']
 assert values.get('city_id','')==''
 assert values['city']!='Беркат-Юрт',result
 assert 'UTC' in ' '.join(result['visible']),result
 tap_control('gps_use_catalog_city')
 time.sleep(1.3)
 chosen=collect_city('grozny-coarse-confirmed')
 assert chosen['state']['city_id']=='grozny',chosen
 assert any('ДУМ ЧР' in t for t in chosen['visible']),chosen
 assert any('UTC+03:00' in t for t in chosen['visible']),chosen
 return dict(city=values['city'],coordinates=[values['lat'],values['lon']],correct_no_silent_substitution=True)
def manualzone():
 profile_reset()
 root=prefs_tree()
 key='manual_ot_zone_43.3256_45.8225'
 ET.SubElement(root,'string',name=key).text='Europe/Moscow'
 write_tree(root)
 result=choose_position('village-with-zone',43.32563,45.82248)
 assert result['state'][key]=='Europe/Moscow'
 assert any('UTC+03:00' in v for v in result['visible']),result
 assert any('расчёт по координатам' in t.lower() for t in result['visible']),result
 after=start('prayer_settings')
 capture('village-zone-reopened')
 assert preferences()[key]=='Europe/Moscow' and any('UTC+03:00' in v for v in texts(after))
 return dict(manual_zone_persisted=True,no_neighbor_source=True)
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
 assert 'android.permission.INTERNET' not in requested, requested[:800]
 note('isolation',dict(internet_permission=False,clock=shell('date','-u').strip()))
 shell('settings','put','system','time_12_24','24')
 if profile=='grozny':
  trial('grozny',fresh_grozny)
 elif profile=='village':
  trial('denied',denied_city)
  trial('gps-off',panel)
  trial('berkat',village)
 elif profile=='coarse':trial('approximate',coarse)
 elif profile=='manualzone':trial('manual-zone',manualzone)
 elif profile=='gudermes':trial('gudermes',gudermes)
 else:raise AssertionError(profile)
 crashes=adb('logcat','-d','-b','crash')
 if PKG in crashes:failures.append('app-crash')
 note('failures',failures)
 assert not failures,failures
checks()

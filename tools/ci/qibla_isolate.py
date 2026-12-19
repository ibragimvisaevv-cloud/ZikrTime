"""Only run on a disposable Android 35 AVD. Refuse installation until isolated."""
from pathlib import Path
import subprocess as sp, json, re, sys, time, hashlib
out=Path('ci-out/offline')
out.mkdir(exist_ok=True,parents=True)
import os
case=os.environ['SENSOR_PROFILE']
assert case in ('before','after','diagnostic','grozny','coarse','village','manualzone','gudermes')
serial=sp.check_output(['adb','get-serialno'],text=True).strip()
assert serial.startswith('emulator-'),serial
def adb(*args,required=True):
 result=sp.run(['adb',*map(str,args)],capture_output=True,text=True,timeout=60)
 if required and result.returncode:raise RuntimeError((args,result.returncode,result.stdout[:300],result.stderr[:300]))
 return result.stdout.strip()
def sh(*args,required=True):return adb('shell',*args,required=required)
def log(tag,**data):
 line=json.dumps(dict(stage=tag,case=case,**data),ensure_ascii=False)
 print('OFFLINE '+line,flush=True)
 with (out/'isolation.jsonl').open('a') as f:f.write(line+'\n')
def block():
 sh('cmd','connectivity','airplane-mode','enable')
 sh('svc','wifi','disable');sh('svc','data','disable')
 sh('cmd','ethernet','set-ethernet-enabled','false',required=False)
 # Even the non-routable dummy interface has default entries in its own
 # table on this AVD. Remove those too, leaving the validation strict.
 for family in ('-4','-6'):
  sh('ip',family,'route','del','default','dev','dummy0','table','dummy0',required=False)
  sh('ip',family,'route','flush','table','all','dev','dummy0',required=False)
 for dev in ['dummy0','eth0','eth1','wlan0','rmnet0','rmnet_data0']:
  sh('ip','link','set','dev',dev,'down',required=False)
def inspect(stage):
 v4=sh('ip','-4','route','show','table','all')
 v6=sh('ip','-6','route','show','table','all')
 links=sh('ip','link','show')
 conn=sh('dumpsys','connectivity')
 active=[x.strip() for x in conn.splitlines() if re.search(r'active default network\s*:',x,re.I)]
 r4=[x for x in v4.splitlines() if re.match(r'^\s*(default|0\.0\.0\.0/0)\b',x)]
 r6=[x for x in v6.splitlines() if re.match(r'^\s*(default|::/0)\b',x)]
 air=sh('settings','get','global','airplane_mode_on')
 (out/(stage+'-routes.txt')).write_text(v4+'\n---ipv6---\n'+v6+'\n---links---\n'+links+'\n'+'\n'.join(active)+'\n')
 isolated=bool(active) and all(x.lower().endswith(('none','null')) for x in active) and not r4 and not r6 and air=='1'
 log(stage,network=active,default4=r4,default6=r6,airplane=air,isolated=isolated,utc=sh('date','+%s'))
 return isolated
assert '1' in (sh('getprop','ro.kernel.qemu'),sh('getprop','ro.boot.qemu'))
assert sh('pm','list','packages','com.zikrtime.app')==''
def adb_mode(mode):
 expected='0' if mode=='root' else '2000'
 for cycle in range(5):
  adb(mode,required=False)
  time.sleep(2)
  adb('wait-for-device')
  if sh('id','-u',required=False)==expected:
   log('adb-ready',mode=mode,attempt=cycle+1)
   return
  time.sleep(2)
 raise RuntimeError('adb did not reattach in '+mode)
time.sleep(5)
adb_mode('root')
# Deny all IPv4 and IPv6 egress even if Ethernet later reconnects.
for tool in ('iptables','ip6tables'):
 sh(tool,'-w','-I','OUTPUT','1','!','-o','lo','-j','DROP')
 sh(tool,'-w','-I','OUTPUT','1','-o','lo','-j','ACCEPT')
 sh(tool,'-w','-P','OUTPUT','DROP')
 sh(tool,'-w','-C','OUTPUT','!','-o','lo','-j','DROP')
 log('egress-deny',tool=tool,verified=True)
block()
if case in ('grozny','gudermes','village','coarse','manualzone'):
 # Set civil date only on the synthetic disconnected AVD before the test APK exists.
 sh('settings','put','global','auto_time','0')
 sh('settings','put','global','auto_time_zone','0')
 sh('cmd','alarm','set-timezone','Etc/UTC')
 import datetime as dt
 stamp=int(dt.datetime(2026,12,19,10,0,tzinfo=dt.timezone.utc).timestamp())
 sh('cmd','alarm','set-time',stamp*1000,required=False)
 if abs(int(sh('date','+%s'))-stamp)>15:sh('date','121910002026.00')
 assert abs(int(sh('date','+%s'))-stamp)<15
 log('fixture-clock',target=stamp,actual=sh('date'))
for i in range(5):
 time.sleep(2)
 if inspect('preflight-'+str(i)):break
 block()
else:raise RuntimeError("No verified isolation. No apps installed.")
time.sleep(2)
assert inspect('before-install')
log('install-begin',sha256=hashlib.sha256(Path('debug.apk').read_bytes()).hexdigest())
adb_mode('unroot')
assert sh('id','-u')=='2000'
try:
 script='qibla_retry_offline' if case in ('before','after','diagnostic') else 'qibla_city_offline'
 rc=sp.call(['python3','-u','tools/ci/'+script+'.py'],timeout=760)
finally:
 sh('am','force-stop','com.zikrtime.app',required=False)
 adb_mode('root')
 for tool in ('iptables','ip6tables'):
  sh(tool,'-w','-C','OUTPUT','!','-o','lo','-j','DROP')
  assert '-P OUTPUT DROP' in sh(tool,'-S','OUTPUT')
 assert inspect('after-test')
 adb_mode('unroot')
sys.exit(rc)

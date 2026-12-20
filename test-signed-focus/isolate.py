"""Only run on a disposable Android 35 AVD. Refuse installation until isolated."""
from pathlib import Path
import subprocess as sp, json, re, sys, time, hashlib
out=Path('evidence')
out.mkdir(exist_ok=True)
area,case=sys.argv[1:3]
assert area in ('focus','settings','pauses','continuity')
assert case in ('a11y','overlay') and (area!='pauses' or case=='overlay')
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
assert sh('getprop','ro.kernel.qemu')=='1' and sh('getprop','ro.build.version.sdk')=='35'
assert sh('pm','list','packages','com.zikrtime.app')==''
adb('root');adb('wait-for-device');assert sh('id','-u')=='0'
# Deny all IPv4 and IPv6 egress even if Ethernet later reconnects.
for tool in ('iptables','ip6tables'):
 sh(tool,'-w','-P','OUTPUT','DROP')
 sh(tool,'-w','-I','OUTPUT','1','-o','lo','-j','ACCEPT')
 sh(tool,'-w','-I','OUTPUT','1','!','-o','lo','-j','DROP')
 rules=sh(tool,'-S','OUTPUT')
 assert '-P OUTPUT DROP' in rules
 (out/(tool+'-rules.txt')).write_text(rules)
 sh(tool,'-w','-C','OUTPUT','!','-o','lo','-j','DROP')
 log('egress-deny',tool=tool,verified=True)
block()
if case in ('a11y','overlay'):
 # Hold no app data over this clock change. Establish a reproducible week/day
 # near a known offline prayer before installing even the empty activities.
 sh('settings','put','global','auto_time','0')
 sh('settings','put','global','auto_time_zone','0')
 sh('cmd','alarm','set-timezone','Etc/UTC')
 import datetime as dt
 hm=(9,27) if area=='pauses' else (10,5)
 stamp=int(dt.datetime(2026,12,19,*hm,tzinfo=dt.timezone.utc).timestamp())
 sh('cmd','alarm','set-time',stamp*1000,required=False)
 if abs(int(sh('date','+%s'))-stamp)>15:sh('date','121909272026.00' if area=='pauses' else '121910052026.00')
 assert abs(int(sh('date','+%s'))-stamp)<15
 log('fixture-clock',target=stamp,actual=sh('date'))
for i in range(5):
 time.sleep(2)
 if inspect('preflight-'+str(i)):break
 block()
else:raise RuntimeError("No verified isolation. No apps installed.")
time.sleep(2)
assert inspect('before-install')
log('install-begin',sha256=hashlib.sha256(Path('target.apk').read_bytes()).hexdigest())
for apk in ('blue','green','control','target'):
 result=adb('install','-r',apk+'.apk')
 assert 'Success' in result,result
 log('installed',apk=apk)
assert inspect('after-install')
path=sh('pm','path','com.zikrtime.app').splitlines()[0].split(':',1)[1]
signed_hash=hashlib.sha256(Path('target.apk').read_bytes()).hexdigest()
installed_hash=sh('sha256sum',path).split()[0]
log('identical',installed=installed_hash,download=signed_hash)
assert signed_hash==installed_hash
# Keep test APK execution in the normal app sandbox and run the UI driver as shell.
adb('unroot');adb('wait-for-device')
assert sh('id','-u')=='2000'
try:
 rc=sp.call(['python3','-u','test-signed-focus/'+area+'.py','59',case],timeout=1910)
finally:
 sh('am','force-stop','com.zikrtime.app',required=False)
 adb('root');adb('wait-for-device')
 for tool in ('iptables','ip6tables'): sh(tool,'-w','-C','OUTPUT','!','-o','lo','-j','DROP')
 assert inspect('after-test')
sys.exit(rc)

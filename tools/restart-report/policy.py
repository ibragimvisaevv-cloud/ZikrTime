from pathlib import Path
import collections,csv,json,re,datetime as dt
D=Path('reports')
items=[]
for d in sorted(D.glob('api*/enabled'))+[D/'api35/friday']:
    api=d.parent.name
    b,a=[json.loads((d/x/'snapshot.json').read_text())for x in ('before','after')]
    assert b['boot']!=a['boot'] and int(a['number'])==int(b['number'])+1
    assert a['prefs']==b['prefs']
    assert a['top']and not any('com.zikrtime.app' in v for v in a['top'])
    assert 'BootReceiver' in (d/'after/startup.txt').read_text()
    assert 'act=android.intent.action.BOOT_COMPLETED' in (d/'after/broadcasts.txt').read_text()
    assert 'android.permission.INTERNET' not in (d.parent/'manifest.txt').read_text()
    if api=='api31':
        assert all('deny' in (d.parent/t).read_text().lower()for t in ('exact-before.txt','enabled-exact-after.txt'))
        assert len(a['active'])==4 and not a['prefs'].get('alarm_on')
    def key(v):return (v['epoch'],v['kind'])
    def schedule(v):
        t=v['block']
        m=re.search(r'policyWhenElapsed:\s+requester=(\S+)\s+app_standby=(\S+)\s+device_idle=(\S+)\s+battery_saver=(\S+)',t)
        e=re.search(r'\bwhenElapsed=(\S+)\s+maxWhenElapsed=(\S+)',t)
        w=re.search(r'\bwindow=(\S+)',t)
        assert m and e and w,t[:580]
        return [w[1],m[1],m[2],m[3],m[4],e[1],e[2]]
    assert sorted(map(key,b['active']))==sorted(map(key,a['active']))
    for old,new in zip(sorted(b['active'],key=key),sorted(a['active'],key=key)):
        assert old['record']!=new['record']
        pre=schedule(old);post=schedule(new)
        print('POLICY',api,d.name,new['kind'],new['epoch'],pre,post)
        if api=='api31':
            assert pre[1]==pre[5] and post[2]==post[5] and post[2].startswith('+364d')
        items.append([api,d.name,new['kind'],new['epoch'],a['uptime'].split()[0],*pre,*post])
labels='window requester app_standby device_idle battery_saver whenElapsed maxWhenElapsed'.split()
with (D/'policy.csv').open('w',encoding='utf-8-sig',newline='')as f:
    w=csv.writer(f)
    w.writerow(['platform','phase','action','origWhen_ms','uptime_after_sec',*('before_'+x for x in labels),*('after_'+x for x in labels)])
    w.writerows(items)
print('POLICY_SUMMARY',len(items),'scheduler records verified')

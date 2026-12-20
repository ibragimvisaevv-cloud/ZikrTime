from pathlib import Path
import json,re,csv,hashlib
D=Path('review')
SHA={'58':'fc1c65dec3d69679f89a8a351f3c7ce95bb09407bda861cd1e9c1adcb9b69bc5','59':'3be320f44c65be0d6c14ff8a3d900366b454d9ba197d6005b2d153e5926c6483'}
certificate='7ae126783c9417f9feeb15e05498eec466f97705f8b1831b4393754108502ccf'
def load(p): return json.loads(p.read_text())
rows=[]; events=[]; kernels=set()
for name in ['58-reopen','59-reopen','59-allow']:
    root=D/name
    version,profile=name.split('-')
    assert set(re.findall(r'certificate SHA-256 digest: (\w+)',(root/'certificate.txt').read_text()))=={certificate}
    apk=(root/'apk-sha256.txt').read_text().split()[0]
    installed=(root/'on-device.txt').read_text().split()[0]
    assert apk==installed==SHA[version]
    assert "package: name='com.zikrtime.app' versionCode='"+version+"'" in (root/'badging.txt').read_text()
    assert 'application-debuggable' not in (root/'badging.txt').read_text()
    assert 'versionCode='+version in (root/'package.txt').read_text()
    for f in ['iptables','ip6tables']:
        assert (root/(f+'.txt')).read_text().splitlines()[:3]==['-P OUTPUT DROP','-A OUTPUT -o lo -j ACCEPT','-A OUTPUT -j DROP']
    net=(root/'network-history.txt').read_text().splitlines()
    start=load(root/'01-home.json')
    adjusted=load(root/'04-adjusted.json')
    final=load(root/'05-result.json')
    assert len(net)>=6 and all('network: none' in x.lower() and start['kernel'] in x for x in net)
    assert start['kernel']==adjusted['kernel']==final['kernel']
    kernels.add(start['kernel'])
    initial=start['due'][0]
    assert initial-start['at']>1200000 and 28000<initial-adjusted['at']<48000
    assert start['due']==adjusted['due'] and final['due'][0]>initial
    assert not any('com.zikrtime.app' in x for x in adjusted['foreground'])
    v=load(root/'notice-verdict.json')
    assert v['version']==version and v['profile']==profile and v['planned']==initial
    assert v['next_day'] and v['service_foreground']==final['fg']
    items=load(root/'notices-final.json')
    dump=(root/'notices-final-system.txt').read_text()
    keys=(root/'notices-final-keys.txt').read_text().splitlines()
    assert all(x['event']!='disconnected' for x in items)
    assert any(x['event']=='ready' for x in items)
    normal=[x for x in items if x['event']=='posted' and x['id']==42]
    fallback=[x for x in items if x['event']=='posted' and x['id']==4281]
    assert len(normal)==v['posts_42'] and len(fallback)==v['posts_4281']
    alarmkey={x['key'] for x in normal}
    if profile=='reopen':
        assert 'deny' in adjusted['exact'] and not final['fg'] and not normal and v['service_restricted']
        assert any('com.zikrtime.app' in x for x in load(root/'02-visible.json')['foreground'])
        assert not any('com.zikrtime.app' in x for x in load(root/'03-home.json')['foreground'])
        assert final['at']-initial>=61000
    if name=='59-reopen':
        assert len(fallback)==v['active_4281']==v['enqueue_4281']==1
        item=fallback[0]
        assert item['key'] in dump and item['key'] in keys
        assert item['channel']=='fajr_alarm' and item['canOpen'] and not item['fgs']
        assert item['title']=='Fajr alarm' and item['text']==item['bigText']=='Android could not start the audible alarm. Check alarm permissions.'
        assert item['key'] in (root/'notices-late-system.txt').read_text()
        assert [x for x in load(root/'notices-late.json')if x.get('id')==4281 and x['event']=='posted']==fallback
        assert not any(x['event']=='removed' and x.get('id')==4281 for x in items)
    else:
        assert not fallback and not v['active_4281'] and not v['dump_4281']
    if name=='59-allow':
        assert 'allow' in adjusted['exact'] and final['fg'] and not v['service_restricted']
        assert normal and len(alarmkey)==v['active_42']==1
        assert normal[0]['key'] in keys and normal[0]['key'] in dump
    assert 'Process: com.zikrtime.app,' not in (root/'final-crash.txt').read_text()
    first=next((x for x in items if x.get('id') in [42,4281]and x['event']=='posted'),{})
    delta=(first['postTime']-initial)if first else None
    print('CASE',name,'SAME_APK',apk,'posted_delta_ms',delta,'denied',v['service_restricted'],'42',len(normal),'4281',len(fallback),'next',final['due'])
    rows.append([name,apk,installed,certificate,start['kernel'],len(net),start['at'],initial,adjusted['at'],adjusted['exact'],adjusted['bucket'],v['service_restricted'],final['fg'],len(normal),len(alarmkey),len(fallback),v['active_4281'],v['enqueue_4281'],delta,final['due'][0],v['after_due_ms']])
    for item in items:
        events.append([name]+[item.get(k) for k in ['at','postTime','event','id','key','channel','title','text','bigText','fgs','canOpen','flags']])
assert len(kernels)==3
for file,columns,lines in [
('checks.csv','case apk_sha256 device_sha256 certificate_sha256 kernel network_checks initial_ms planned_ms adjusted_ms exact_access standby_bucket service_restricted foreground posts_42 keys_42 posts_4281 active_4281 enqueue_4281 first_notice_delay_ms next_alarm_ms observed_ms',rows),
('notifications.csv','case at_ms post_ms event id key channel title text big_text foreground can_open flags',events)]:
    with (D/file).open('w',encoding='utf-8-sig',newline='')as f:
        writer=csv.writer(f)
        writer.writerow(columns.split())
        writer.writerows(lines)
(D/'README.md').write_text(Path('tools/release-report/README.md').read_text())
with (D/'SHA256SUMS').open('w')as f:
    for p in sorted(D.rglob('*')):
        if p.is_file()and p!=D/'SHA256SUMS':
            f.write(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(D).as_posix()+'\n')
print('COMPLETE',len(rows),'profiles')

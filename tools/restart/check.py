from pathlib import Path
import collections,json,sys
D=Path('evidence')
results=[]
def same(x,y):return x==y
def check(name,a,b=True):
    print('ZT_CHECK',name,a==b,'got',a,'expected',b)
    results.append(dict(check=name,ok=a==b,actual=a,expected=b))
def counts(r):return dict(collections.Counter(a['kind']for a in r['active']))
def times(r):return sorted((a['kind'],a['epoch'])for a in r['active'])
for c in ['enabled','friday']:
    pre,post=[json.loads((D/c/z/'snapshot.json').read_text())for z in ('before','after')]
    check(c+' new kernel',pre['boot']!=post['boot'])
    check(c+' boot count',int(post['number'])-int(pre['number']),1)
    check(c+' saved choices',pre['prefs']==post['prefs'])
    check(c+' onboarding',post['prefs'].get('onboarded'),'true')
    check(c+' city',post['prefs'].get('city_id'),'grozny')
    check(c+' Friday',post['prefs'].get('reading_enabled_FRIDAY'),'true')
    for key in ['notify','alarm_on','prayer_check_enabled','reading_enabled_BEDTIME']:
        check(c+' '+key,post['prefs'].get(key),'true' if c=='enabled' else 'false')
    expected={'READING_REMINDER':2,'FAJR_ALARM':1,'PRAYER_CHECK_REMINDER':1,'PrayerAlarmReceiver':1}if c=='enabled'else {'READING_REMINDER':1}
    check(c+' before Android alarm counts',counts(pre),expected)
    check(c+' restored Android alarm counts',counts(post),expected)
    check(c+' planned times',times(pre),times(post))
    check(c+' recorded epochs',all(a['epoch']for a in post['active'])and bool(post['active']))
    check(c+' no UI opened',not any('com.zikrtime.app' in x for x in post['top']))
(D/'checks.json').write_text(json.dumps(results,indent=2))
if not all(x['ok']for x in results):sys.exit(1)
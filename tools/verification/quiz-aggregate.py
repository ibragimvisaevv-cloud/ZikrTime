from pathlib import Path
import collections,csv,datetime,gzip,hashlib,io,json,re,sys,zipfile
langs='az en kk ky tg tr uz'.split()
targets=json.loads(Path('tools/verification/quiz-ids.json').read_text())
assert len(set(targets))==len(targets)==101
out=Path('summary')
out.mkdir(exist_ok=True)
def write(name,items):
    if not items:return
    with (out/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(items[0]))
        w.writeheader();w.writerows(items)
def get(f,delimiter='\t'):
    return list(csv.DictReader(f.open(encoding='utf-8-sig',newline=''),delimiter=delimiter)) if f.exists() else []
def text(f):
    return f.read_text('utf-8-sig',errors='replace') if f.exists() else ''
summary=[]
detail=[]
rounds=[]
actions=[]
for lang in langs:
    d=Path('gather')/('quiz-results-'+lang)
    source=Path('app/src/main/assets/quiz/'+lang+'.json')
    bank={x['id']:x for x in json.loads(text(source))['questions'] if x['id'] in targets}
    rows=get(d/'quizproof/items.tsv')
    flow=get(d/'quizproof/rounds.tsv')
    actions.extend(rows)
    rounds.extend([dict(lang=lang,**x) for x in flow])
    checks={}
    for step in ('preinstall','prelaunch','after'):
        p=text(d/('route-proof-'+step+'.txt'))
        checks[step]=bool('uid=0' in p and re.search(r'(?m)^enabled\s*$',p) and re.search(r'(?mi)^Active default network:\s*none\s*$',p) and re.search(r'(?m)^eth0\s+DOWN',p)
                          and 'IP -4' in p and 'IP -6' in p and not re.search(r'(?m)^\s*(default|0\.0\.0\.0/0|::/0)( |$)',p))
    manifests=list(d.glob('*.apk.txt'))
    perms=len(manifests)==2 and all('android.permission.INTERNET' not in text(x) and x.stat().st_size>0 for x in manifests)
    network=perms and all(checks.values())
    done=0
    for i in targets:
        q=bank[i]
        hits=[r for r in rows if r.get('id')==i and r.get('lang')==lang]
        def ok(point):
            try:
                match=[r for r in hits if r['expectedPoint']==str(point)]
                if len(match)!=1:return False
                x=match[0]
                return (x['status']==x['finish']==x['doubleTap']=='PASS' and x['answersDelta']=='1'
                  and x['minutesDelta']=='0' and x['pointsDelta']==str(point)
                  and (x['recreate']=='PASS' if point else True)
                  and sorted(x['order'])==list('0123') and x['order'][int(x['slot'])]==x['canonical']
                  and int(q['answer']==int(x['canonical']))==point
                  and x['reference']==q['source']['reference']
                  and q['source']['url'].startswith('https://')
                  and int(x['infoChars'])==len(q['info'].encode('utf-16-le'))//2
                  and int(x['level'])==q['difficulty'] and x['topic']==q['cat'])
            except (ValueError,TypeError,KeyError,IndexError):
                return False
        yes,no=ok(1),ok(0)
        passed=network and yes and no and len(hits)==2
        done+=int(passed)
        detail.append(dict(lang=lang,id=i,level=q['difficulty'],category=q['cat'],question=q['q'],correct='PASS' if yes else 'not verified',incorrect='PASS' if no else 'not verified',
            double_tap='PASS' if yes and no else '',activity_recreate='PASS' if yes else '',points='1 / 0' if yes and no else '',minutes='0 / 0' if yes and no else '',
            feedback='PASS' if yes and no else '',reference='PASS' if yes and no else '',link_button='PASS' if yes and no else '',opened='no',network_isolated=network,attempts=len(hits),
            status='PASS' if passed else 'FAIL' if hits else 'untested',error=' | '.join(str(x.get('error')) for x in hits if x.get('status')!='PASS'),
            artifact='quiz-results-'+lang,prompt=i+'-prompt.jpg' if yes else '',info=i+'-feedback.jpg' if yes else '',source=i+'-source.jpg' if yes else ''))
    expected={'ordinary':10,'topic-cards':10,'replay':0,'review':0,'training':0,'blocking-preview':10}
    flowok=sum(1 for name,bonus in expected.items() if sum(x.get('scenario')==name and x.get('stage')=='RESULT' and x.get('status')=='PASS' and x.get('minutes')==str(bonus) and x.get('points')==('2' if name=='training' else '3') for x in flow)==1)
    photos=sum(1 for i in targets for slot in ('prompt','feedback','source') if (d/'quizproof'/f'{i}-{slot}.jpg').is_file())
    stable='OK (2 tests)' in text(d/'instrument.txt')
    success=done==len(targets) and network and stable and len(rows)==len(targets)*2 and photos==len(targets)*3 and len(flow)==flowok==6
    summary.append(dict(lang=lang,expected=len(targets),passed=done,attempts=len(rows),scores=sum(int(x['pointsDelta']) for x in rows if x.get('pointsDelta') in ['0','1']),rounds=flowok,photos=photos,**checks,no_internet_permission=perms,instrumentation=stable,sha256=hashlib.sha256(source.read_bytes()).hexdigest(),status='PASS' if success else 'FAIL'))
    print('LANGUAGE',json.dumps(summary[-1]),flush=True)
write('results.csv',detail);write('coverage.csv',summary);write('rounds.csv',rounds);write('attempts.csv',actions)
totals=dict(languages=len(langs),passed_languages=sum(x['status']=='PASS' for x in summary),localized_ids=len(detail),passed_ids=sum(x['status']=='PASS' for x in detail),attempts=len(actions),rounds=sum(x['rounds'] for x in summary),screenshots=sum(x['photos'] for x in summary),failures=[{'id':x['id'],'lang':x['lang'],'error':x['error']}for x in detail if x['status']!='PASS'])
(out/'totals.json').write_text(json.dumps(totals,ensure_ascii=False,indent=2))
print('TOTALS',json.dumps({k:v for k,v in totals.items() if k!='failures'}),flush=True)

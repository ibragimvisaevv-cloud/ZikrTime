from pathlib import Path
import collections,csv,hashlib,sys
def digest(path, ios=False):
 data=collections.defaultdict(list)
 with Path(path).open('r',encoding='utf-8-sig') as f:
  for row in csv.DictReader(f):
   city=row['city_id' if ios else 'id']
   source=row['source'] if ios else 'published' if row['source']!='CALC' else 'polar' if row['polar']=='true' else 'calculated'
   raw=','.join([city,row['date'],source,row['zone']]+[row[k] for k in ('fajr','sunrise','dhuhr','asr','maghrib','isha')])
   data[city].append(raw)
 assert len(data)==146
 assert all(len(set(v))==733 for v in data.values())
 return {key:hashlib.sha256(('\n'.join(sorted(value))+'\n').encode()).hexdigest() for key,value in sorted(data.items())}
if __name__ == '__main__':
 expected=dict(line.strip().split() for line in Path('ios/Tests/android-expected.txt').read_text().splitlines())
 actual=digest('ci-out/ios-sweep.csv',True)
 output=Path('ci-out/parity.csv')
 with output.open('w') as f:
  writer=csv.writer(f)
  writer.writerow(['id','android_sha256','swift_sha256','equal'])
  for city in sorted(set(expected)|set(actual)):
   writer.writerow([city,expected.get(city),actual.get(city),expected.get(city)==actual.get(city)])
   if actual.get(city)!=expected.get(city): print('IOS_DIFF', city, actual.get(city))
 print('Swift/Android equality:',sum(expected.get(k)==v for k,v in actual.items()),'of',len(expected),'cities; dates, six times, source type and zone.')
 assert expected==actual

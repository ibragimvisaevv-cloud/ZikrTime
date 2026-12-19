from pathlib import Path
import collections,csv,hashlib,sys
def digest(path, ios=False):
 data=collections.defaultdict(list)
 with Path(path).open('r',encoding='utf-8-sig') as f:
  for row in csv.DictReader(f):
   city=row['city_id' if ios else 'id']
   source=row['source'] if ios else 'published' if row['source']!='CALC' else 'polar' if row['polar']=='true' else 'calculated'
   raw=','.join([city,row['date'],source,row['zone']]+[row[k] for k in ('fajr','sunrise','dhuhr','asr','maghrib','isha')])
   shifts=','.join(row[k+'_shift'] for k in ('fajr','sunrise','dhuhr','asr','maghrib','isha'))
   zone=row['utc_offset_at_noon']
   seconds=int(zone) if ios else 0 if zone=='Z' else (1 if zone[0]=='+' else -1)*(int(zone[1:3])*3600+int(zone[4:])*60)
   data[city].append(raw+','+shifts+','+str(seconds))
 assert len(data)==146
 assert all(len(set(v))==733 for v in data.values())
 return {key:hashlib.sha256(('\n'.join(sorted(value))+'\n').encode()).hexdigest() for key,value in sorted(data.items())}
if __name__ == '__main__' and len(sys.argv)>1:
 android=digest(sys.argv[1])
 if len(sys.argv)==2:
  print(''.join(f"{key} {value}\n" for key,value in android.items()),end="")
 else:
  swift=digest(sys.argv[2],True)
  bad=[key for key in sorted(set(android)|set(swift)) if android.get(key)!=swift.get(key)]
  print(len(android)-len(bad),'cities with all dates and times identical. Divergences:',bad)
  assert not bad
elif __name__ == '__main__':
 expected=dict(line.strip().split() for line in Path('ios/Tests/android-expected.txt').read_text().splitlines())
 actual=digest('ci-out/ios-sweep.csv',True)
 output=Path('ci-out/parity.csv')
 with output.open('w') as f:
  writer=csv.writer(f)
  writer.writerow(['id','android_sha256','swift_sha256','equal'])
  for city in sorted(set(expected)|set(actual)):
   writer.writerow([city,expected.get(city),actual.get(city),expected.get(city)==actual.get(city)])
   if actual.get(city)!=expected.get(city): print('IOS_DIFF', city, actual.get(city))
 if actual.get("birobidzhan")!=expected.get("birobidzhan"):
  with open("ios/Tests/birobidzhan.csv") as f:
   reference={r["date"]:r for r in csv.DictReader(f)}
  with open("ci-out/ios-sweep.csv") as f:
   for row in csv.DictReader(f):
    if row["city_id"]!="birobidzhan": continue
    for name,value in reference[row["date"]].items():
     if row[name]!=value: print("Birobidzhan discrepancy",row["date"],name,value,row[name])
 print('Swift/Android equality:',sum(expected.get(k)==v for k,v in actual.items()),'of',len(expected),'cities; dates, six times, source type, day shifts, zone and UTC offset.')
 assert expected==actual

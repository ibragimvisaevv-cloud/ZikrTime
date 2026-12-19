from pathlib import Path
import csv, subprocess, re, hashlib, concurrent.futures as cf
import imageio_ffmpeg
d=Path("deliver")
r=list(csv.reader((d/'records/recordings.csv').open(encoding='utf-8-sig')))[1:]
ff=imageio_ffmpeg.get_ffmpeg_exe()
def check(rec):
    group,kind,rel,n,sha=rec
    f=d/rel
    assert hashlib.sha256(f.read_bytes()).hexdigest()==sha and f.stat().st_size==int(n)
    job=subprocess.run([ff,'-nostdin','-v','error','-xerror','-threads','2','-i',str(f),'-map','0:v:0','-fps_mode','passthrough','-enc_time_base','demux','-progress','pipe:1','-nostats','-f','null','-'],capture_output=True,text=True)
    stats=dict(x.split('=',1) for x in job.stdout.splitlines() if '=' in x)
    frames=int(stats.get("frame","0"))
    print("MEDIA",rel,frames,stats.get('out_time'),job.returncode,job.stderr[:180])
    assert not job.stderr.strip() and job.returncode==0 and frames>0 and stats.get('progress')=='end'
    return [rel,frames,stats.get("out_time"),sha]
with cf.ThreadPoolExecutor(2) as pool:out=list(pool.map(check,r))
with open('media.csv','w',encoding='utf-8-sig',newline='')as f:
    w=csv.writer(f)
    w.writerow(['Видео','Декодировано кадров','Длительность','SHA256'])
    w.writerows(out)
print("MEDIA VALIDATED",len(out),sum(x[1] for x in out),len(set(x[3] for x in out)))
assert len(out)==20

from pathlib import Path
import collections,csv,hashlib,html,json,os,re,shutil,sys
def read(p):
    return p.read_text(encoding="utf-8-sig")
def load(p):
    return json.loads(read(p))
def put(p,t):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(t,encoding="utf-8")
def copy(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(src,dst)
def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()
def rows(f):
    with f.open(encoding="utf-8-sig",newline='') as h:
        return list(csv.DictReader(h,delimiter='\t' if f.suffix=='.tsv' else ';'))
def table(f,head,data):
    f.parent.mkdir(parents=True,exist_ok=True)
    with f.open('w',encoding='utf-8-sig',newline='') as h:
        w=csv.writer(h,delimiter=';')
        w.writerow(head)
        for row in data:
            assert len(row)==len(head)
            w.writerow(row)
def seal(folder):
    paths=sorted(x for x in folder.rglob('*') if x.is_file() and x!=folder/'SHA256SUMS.txt')
    put(folder/'SHA256SUMS.txt','\n'.join(f'{sha(x)}  {x.relative_to(folder).as_posix()}' for x in paths)+'\n')
    print("SEALED",folder,len(paths))
full=Path('archive')
small=Path('deliver')
extra=Path('additional')
bank=Path("app/src/main/assets/quiz")
targets=load(Path("audit-reshoot/targets.json"))

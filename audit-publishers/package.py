"""Save a repeatable, offline check alongside the CSVs and extra input snapshots."""
from pathlib import Path
from importlib.metadata import version
import hashlib,shutil
out=Path('publisher-58')
for p in [Path('cal/version.txt'),Path('cal/daily.csv'),*Path('app/src/main/assets/prayer/alternatives').glob('*.tsv')]:
    target=out/p
    target.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(p,target)
for p in Path("audit-publishers").rglob("*"):
    if p.suffix not in (".py", ".md", ".txt"):continue
    dest=out/p
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(p,dest)
shutil.copyfile(Path("audit-publishers/README.md"),out/'README.md')
(out/'requirements.txt').write_text(''.join(n+'=='+version(n)+'\n'for n in ('beautifulsoup4','lxml','pypdf','openpyxl')))
files=sorted([p for p in out.rglob('*') if p.is_file() and p!=out/'SHA256SUMS'])
(out/'SHA256SUMS').write_text(''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out).as_posix()}\n' for p in files))
print("READ packaged files",len(files),sum(p.stat().st_size for p in files))

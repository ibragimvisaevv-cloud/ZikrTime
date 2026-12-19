from pathlib import Path
src=Path('tools/ci/guide_journeys.py')
exec(compile(src.read_text(),str(src),"exec"))
print("GUIDE",Path('ci-out/guide-passed.json').read_text())

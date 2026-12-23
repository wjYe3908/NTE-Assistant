from pathlib import Path
base=Path(__file__).resolve().parents[1]/'build'
app=base/'dist'/'Coffee'
assert (app/'Coffee.exe').is_file()
paths=sorted(app.rglob('*'), key=lambda p: len(p.parts), reverse=True)
with (base/'remove.nsh').open('w',encoding='utf-8-sig') as out:
    for p in paths:
        cmd='RMDir' if p.is_dir() else 'Delete'
        out.write(f'{cmd} "$INSTDIR\\{p.relative_to(app)}"\n')


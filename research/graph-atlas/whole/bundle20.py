"""Pack only committed numerical evidence and offline readers; check archive in memory."""
import hashlib
from pathlib import Path
import subprocess
import sys
import zipfile


def git(*args):
    return subprocess.check_output(["git",*args]).decode().strip()


def put(z,name,data):
    info=zipfile.ZipInfo(name)
    info.external_attr=0o644<<16
    z.writestr(info,data,compress_type=zipfile.ZIP_STORED if name.endswith(".xz") else zipfile.ZIP_DEFLATED)


def verify(path):
    assert __debug__
    with zipfile.ZipFile(path) as z:
        assert not z.testzip()
        seen={"SHA256SUMS"}
        for row in z.read("SHA256SUMS").decode().splitlines():
            sha,name=row.split("  ",1)
            assert name not in seen and not Path(name).is_absolute() and ".." not in Path(name).parts
            assert hashlib.sha256(z.read(name)).hexdigest()==sha
            seen.add(name)
        assert len(seen)==len(z.namelist()) and seen==set(z.namelist())
    print(path,len(seen),path.stat().st_size,hashlib.sha256(path.read_bytes()).hexdigest())


def package(path):
    assert __debug__ and not path.exists()
    commit=git("rev-parse","HEAD")
    paths=["whole/"+key+".py" for key in
           ("offline20","order20","coverage20","chance20","quality_uncertainty20","root_quality20","report20",
            "path_controls20","depth_curve20","overlap20","test_order20","test_path_controls20","bundle20")]
    paths+=["whole/test_report20.cjs","whole/report20.html.in","whole/TWENTIETH.md","twentieth-inputs.md","twentieth-acquisition.md"]
    paths+=["results/twentieth-"+key+".csv" for key in ("inventory","overlap","families")]
    paths+=git("ls-files","whole/results/twentieth").splitlines()
    assert len(set(paths))==len(paths) and not git("status","--short","--",*paths)
    assert all(Path(p).suffix in {".xz",".sha256",".csv",".md",".py",".in",".html",".cjs"} for p in paths)
    readme=f"""# Проверка на 39 парах Jira и Git

Откройте whole/results/twentieth/report.html в браузере. Для просмотра сеть не нужна.
Основные числа и ограничения описаны в whole/TWENTIETH.md.
Внутренние ссылки на программу извлечения данных и другие серии доступны в полной версии
https://github.com/moleus/cpg_rca/tree/{commit}/research/graph-atlas

Команды выполняются в каталоге распакованного архива с Python 3.11+ и NumPy.
Проверка оценок читает числовые массивы без доступа к сети.

    python3 -Bm whole.offline20
    python3 -Bm unittest whole.test_order20 whole.test_path_controls20

Следующие команды пересоздают отдельные таблицы и HTML из этих же входов.
Проверка контрольных сумм через sha256sum рассчитана на Linux.

    python3 -Bm whole.coverage20
    python3 -Bm whole.root_quality20
    python3 -Bm whole.quality_uncertainty20
    python3 -Bm whole.chance20
    python3 -Bm whole.path_controls20
    python3 -Bm whole.overlap20
    python3 -Bm whole.depth_curve20
    python3 -Bm whole.report20
    sha256sum --check --quiet SHA256SUMS

Проверить фильтры, карточки и ползунок с установленным Node.js можно командой node whole/test_report20.cjs.

В комплекте нет исходных карточек, текстов функций и кэшей программы.
Контрольные суммы export.sha256 и reader.sha256 относятся к материалам полного эксперимента.
Проверка воспроизводит ранги distant из рангов registered, считает попадания обоих методов
и проверяет измеренные расстояния. Для повторного извлечения графа и вычисления исходных
оценок registered нужны полные входы. Изменения состава сообщений проверялись после
раскрытия ответов и не меняют зарегистрированные ранги.
"""
    with zipfile.ZipFile(path,"x") as z:
        entries=[]
        for name in sorted([*paths,"README.md"]):
            raw=readme.encode() if name=="README.md" else Path(name).read_bytes()
            put(z,name,raw)
            entries.append(hashlib.sha256(raw).hexdigest()+"  "+name+"\n")
        put(z,"SHA256SUMS","".join(entries).encode())
    verify(path)


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==3
    {"pack":package,"check":verify}[sys.argv[1]](Path(sys.argv[2]))

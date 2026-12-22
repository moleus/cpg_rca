# Проверка сборки до анализа PathMass

Рабочая ветка обновлена fast-forward до 9db044665ba143cfe3a648ea761e949f9cf55c24. Проверены SHA-256 блокировки a828ab545b96b3d40e78ca1d19d28f7b0d070c48dcaa6604d25b65701ebd93da и всех 66 перечисленных файлов. Новые проекты не открывались. Java PathMassTest прошёл, test_path_mass и test_nineteenth_policy дали по четыре успешных теста. Проверки frame_sites.t и nineteenth_inputs.t дали 99 успешных проверок без дополнительного локального реестра.

## Отрицательный контроль сборки

Первое сравнение синтетического проекта провалилось. После снятия Q и J отсутствовали 16 строк, первая из них L с полями 2, 1, 1. В качестве эталона были взяты классы из 17-й серии с VariableCoverage, а новая копия Whole была собрана без прежнего наблюдателя. Причину удалось отделить от эффекта PathMass. Для обычной сборки эталонная сторона теперь компилирует Whole из исходного файла. Для поздних серий в отдельной временной копии повторены прежние преобразования coverage_replay и variable_census. У Whole снимается final, конструктор создаёт VariableCoverage. Исходные классы, скрипт хука, правила и блокировки остаются прежними. [Сборка](stage_mass_replay.py) и [побайтовый тест](test_mass_hook.py) используют два синтетических файла с логом, условием, полем, вызовом и кадром.

| Эталон | Выгрузка M/N/E/C | Байт после снятия Q и J | SHA-256 обеих сторон |
|---|---|---:|---|
| Обычный | нет | 5376 | 7635fa572efb03a88aeb1b697f443d92e087bec17d1a36f1468b06dbda6b8868 |
| Обычный | да | 6307 | ec995f868220930a732d3ddf427eafccfb44ce37d77d4c4d3e6147e63a589782 |
| VariableCoverage | нет | 5703 | fe65cfc2f51a4adc3a01ebf22672b3a198d9756e987b83e35b293b5f8778c554 |
| VariableCoverage | да | 6634 | 4018dd036ba68621890c24539a75ec8ce29f8648c04db95d6bb95d22df893a7c |

Все четыре потока совпали побайтно. В каждом есть все три Q и положительные J по всем каналам до фильтрации. Эти тесты сами по себе не доказывают эквивалентность на реальных проектах.

## Как повторить

Выполнять из research/graph-atlas с JDK 21.0.13. ORIGINAL_CLASSES указывает на проверенные классы 17-й серии, RUN на их родительский каталог. Рабочий каталог S должен быть новым.

```bash
set -eu -o pipefail
export ORIGINAL_CLASSES RUN
export PYTHONPATH="$PWD:$PWD/whole" PYTHONHASHSEED=0
export S=$(mktemp -d /dev/shm/mass.XXXXXXXX)
sha256sum --quiet -c results/nineteenth-lock.sha256
prove atlas/frame_sites.t atlas/nineteenth_inputs.t
(cd whole && python3 -Bm unittest test_path_mass)
python3 -Bm unittest atlas.test_nineteenth_policy
mkdir -p "$S/plain"
javac -proc:none -cp "$ORIGINAL_CLASSES" -d "$S/plain" whole/Whole.java
python3 -B whole/stage_mass_replay.py "$S/build" "$ORIGINAL_CLASSES" plain
java -cp "$S/build:$ORIGINAL_CLASSES" PathMassTest
ORIGINAL_CLASSES="$S/plain:$ORIGINAL_CLASSES" PM_CLASSES="$S/build" python3 -Bm unittest whole.test_mass_hook
python3 -B whole/stage_mass_replay.py "$S/census" "$ORIGINAL_CLASSES" census
java -cp "$S/census:$ORIGINAL_CLASSES" PathMassTest
PM_CLASSES="$S/census" python3 -Bm unittest whole.test_mass_hook
```

До работы df показывал 28 868 608 свободных байт. Восстановимо сжаты только 326 CSV из дублирующего кэша старой проверки. Каждая копия сначала совпала с двумя другими версиями, а после упаковки проверена декомпрессией и хешем. Размер изменился с 44 323 550 до 7 031 857 байт. На облаке проверка и восстановление выполняются через `python3 -B /workspace/full-lab/pm/cache.py check` и `python3 -B /workspace/full-lab/pm/cache.py restore`. Сохранены оригиналы, контрольные точки и манифест. Старые правила не изменялись. Для серии 15 отдельного файла fifteenth-lock.sha256 в этом репозитории нет. Отсутствие такого файла обнаружилось при составлении перечня проверок, для этой серии сверяются манифесты, receipts и индекс SHA256SUMS.

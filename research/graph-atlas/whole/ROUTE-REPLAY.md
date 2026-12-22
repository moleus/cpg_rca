# Как проверить сравнение маршрутов

[Результаты 238](ROUTES.md) · [Качество входа](ROUTE-INPUTS.md) · [Четыре диагностики и коллекции](ROUTES-18.md)

## Последовательность публикаций

Использованы только известные результаты и метки обычных функциональных дефектов. Запечатывание отделяет новый расчёт от последующего соединения таблиц. Это не слепое тестирование. Ни одна предыдущая оценка не заменена.

| Стадия | Проверенный коммит |
|---|---|
| Правила и план | [21ffc1b](https://github.com/moleus/cpg_rca/commit/21ffc1b3b2f1cfeba4cd051a7a5f2e2fd6852be0) |
| Проверка потоков и свидетелей | [0326315](https://github.com/moleus/cpg_rca/commit/0326315774530696d33624d38e5ff41fef8eb228) |
| Анализатор коллекций и синтетические случаи | [1d0de7b](https://github.com/moleus/cpg_rca/commit/1d0de7b5cf186fd77c0193e12ac400f568cec265) |
| Ранжирования 238 до соединения с разметкой | [9915e29](https://github.com/moleus/cpg_rca/commit/9915e29b634ad54794bd53e8c18f526da15c8272) |
| Первые парные результаты 238 | [3abc62c](https://github.com/moleus/cpg_rca/commit/3abc62c346ba68750dd888f03a9c30b21321694f) |
| Свидетельства и оценки геттеров | [3820e4a](https://github.com/moleus/cpg_rca/commit/3820e4a82409b277359924841e443b4af34577a4) |
| Диагностика 18 и проверка коллекций | [1e52446](https://github.com/moleus/cpg_rca/commit/1e52446c8f4dfddf05305843d0525e17aec7ab84) |
| Альтернативы одному пути до сопоставления с метками | [1b15d38](https://github.com/moleus/cpg_rca/commit/1b15d38c5c41d3d863f71e54a6f3355448eb49e7) |
| Результаты альтернатив и план удалений | [00221ec](https://github.com/moleus/cpg_rca/commit/00221ecab62c327ae9d8f29aade2ddc00d02edd3) |
| Квитанции до оценки удалений | [6b6ac0d](https://github.com/moleus/cpg_rca/commit/6b6ac0d42f11cfd3ee066a179d92f19da37c4d72) |
| Удаления, сопоставление архивов и парные расчёты | [8c5147c](https://github.com/moleus/cpg_rca/commit/8c5147c529439c46d1129f2fc7e0eb8fa5d48d42) |

## Проверки без исходных текстов Apache

Из research/graph-atlas в Git с историей перечисленных ревизий. На облаке использованы Python 3.13.5, NumPy, Perl, JDK 21.0.13 и zstd. Не отключать assert. Для сравнения архивов E указывает на каталог research/rca-evidence ревизии [61aee52](https://github.com/moleus/cpg_rca/tree/61aee5224dc357846c9017a79742b81e2ff782aa/research/rca-evidence). Файл ZIP читается только как данные. Сценарии из архива при этой проверке не исполняются.

```bash
set -eu -o pipefail
export PYTHONPATH="$PWD:$PWD/whole${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
perl atlas/index_sums.pl --check
sha256sum --quiet -c results/{seventeenth,eighteenth}-lock.sha256
prove atlas/decision_paths.t atlas/delivery_paths.t
python3 -Bm unittest whole.test_routes whole.test_route_repair whole.test_route_results whole.test_collection_score
python3 -B whole/route_quality.py
tmp=$(mktemp -d)
git show HEAD:research/graph-atlas/rca-1482-lab.zip > "$tmp/lab.zip"
python3 -B whole/route_inputs.py "$tmp/lab.zip" "$E/quality/catalog.csv"
git diff --exit-code -- whole/results
```

Команда проверки индекса сверяет опубликованные файлы Git. Отдельно проверяются изменения в рабочем каталоге. Ветку со снимком данных можно читать из другой локальной копии репозитория.

## Частные входы и повторение полного расчёта

Для воспроизведения нужны сохранённые снимки и потоки Whole, включая исходные наблюдения и запечатанные численные признаки. Они не входят в новые таблицы. L указывает на каталог лаборатории с ninth/w и архивами из [stored_graphs.py](stored_graphs.py). W17 и W18 указывают на каталоги w из [17-й](SEVENTEENTH.md) и [18-й](EIGHTEENTH.md) серий. Подготовка OUTPUT с NPZ и WHOLE_CLASSES описана в [повторе line-transfer](LINE-TRANSFER.md#private-source-replay). Использовать те же зафиксированные классы Whole с Extra и Coverage. Записать пути в окружение перед командами. Рабочие каталоги с Git-объектами должны быть восстановлены заранее. Для нового независимого прогона нужен пустой каталог S.

```bash
export L W17 W18 OUTPUT WHOLE_CLASSES
export RUN="$(dirname "$WHOLE_CLASSES")"
export S=$(mktemp -d /dev/shm/routes.XXXXXXXX)
export TMPDIR="$S" COLLECTION_CLASSES="$S/classes"
mkdir -p "$COLLECTION_CLASSES"
python3 -B whole/routes_extract.py "$L" "$W17" "$S/route-streams"
python3 -B whole/routes_seal.py "$OUTPUT"
python3 -B whole/routes_evaluate.py "$OUTPUT" 9915e29b634ad54794bd53e8c18f526da15c8272
python3 -B whole/route_quality.py
git diff --exit-code -- whole/results/routes

echo "eb8703a2460fce680c4c7aa2015c1baecd59c78da72f55fa6ede659b3cfc6c34  whole/CollectionOrigins.java" | sha256sum -c -
javac -proc:none -cp "$WHOLE_CLASSES" -d "$COLLECTION_CLASSES" whole/CollectionOrigins.java whole/RouteSyntax.java
python3 -Bm unittest whole.test_collection_origins
ATLAS_INTAKE=seventeenth python3 -Bm atlas.route_dumps "$W17" "$OUTPUT/seventeenth/dumps"
ATLAS_INTAKE=eighteenth python3 -Bm atlas.route_dumps "$W18" "$S/dumps18"
ATLAS_INTAKE=seventeenth python3 -Bm atlas.collection_reader "$W17" "$S/collection"
ATLAS_INTAKE=eighteenth python3 -Bm atlas.collection_reader "$W18" "$S/collection"
python3 -B whole/collection_seal.py "$S/collection"
python3 -B whole/collection_evaluate.py 3820e4a82409b277359924841e443b4af34577a4
ATLAS_INTAKE=eighteenth python3 -Bm atlas.route_syntax "$W18"
python3 -B whole/route18.py "$S/dumps18" "$W18"

python3 -B whole/route_repair.py "$OUTPUT" "$W17" "$S"
python3 -B whole/route_compare.py 1b15d38c5c41d3d863f71e54a6f3355448eb49e7 "$OUTPUT" "$W17" "$S"
python3 -B whole/route_cuts.py "$OUTPUT" "$W17"
python3 -B whole/route_cut_eval.py 6b6ac0d42f11cfd3ee066a179d92f19da37c4d72 "$OUTPUT"
python3 -Bm unittest whole.test_routes whole.test_route_repair whole.test_route_results whole.test_collection_score whole.test_collection_origins
git diff --exit-code -- whole/results
```

В каждом потоке проверяются ключ снимка, родитель, манифест путей, хеш корней, SHA-256 исходного gzip, конечный дайджест графа, последовательность методов и длина деревьев. При чтении zstd проверяется также несжатый поток и повторное получение исходного gzip. Для 222 снимков использованы пакеты, для шести из серии 13 и десяти из серии 17 отдельные gzip. Переупаковка сохраняет содержимое. Предшественники в деревьях P уже выбраны алгоритмом Whole. Формат вывода с деревьями не содержит всех смежных рёбер. Для проверки альтернатив на 10 + 4 снимках прочитаны все M/N/E/C. Ни один файл или метод не отброшен по размеру.

Порядок численных векторов закреплён хешем последовательности issue, ID и ключа метода. Баллы записаны в SHA-256 как little-endian float64. Списки продвинутых ID и базовые векторы полностью задают порядок. На границе Top-10 сохранены значение порога, число строго выше порога и число равных. Второй расчёт использует накопленные размеры групп одинаковых баллов. Тот же расчёт проверен на исторических местах, отдельно проверены сдвиги при продвижении. Нулевой ранг при пустой разметке не считается попаданием.

## Проверки, ошибки и хранение

Прошли 16 тестов Python и 86 проверок Perl. Первоначальная проверка чтения структурного графа остановилась на ACE-307. Читатель ожидал LF после splitlines(), хотя этот метод уже удалил разделитель. Исправлен только читатель. Повторный запуск проверил все 14 снимков, а повторение диагностики 18 сохранило байты таблиц. В основной оценке дополнительный срез shifted был восстановлен при повторной агрегации тех же 8 092 квитанций. Старые сбои стороннего прохода по DRILL-3045, DRILL-7440 и DRILL-7919 сохранены в previous_error. Обе исходные оценки здесь доступны и проверены. Ошибки разбора и разрешения типов при неполном classpath не скрыты.

В облаке только три дублирующих top.tsv из choice-hash серий 12–14 сжаты с 10 721 693 до 974 612 байт. Идентичные оригиналы choice, входы, контрольные точки и исходные артефакты сохранены. Повторная сверка проходит командой `python3 -B /workspace/full-lab/routes/cache.py check`. Перед использованием старых каталогов повторного прогона восстановить дубли командой `python3 -B /workspace/full-lab/routes/cache.py restore`. Манифест и zstd остаются на месте. Только временные данные этого прогона в /dev/shm/routes допустимо очистить после сверки Git и при наличии исходных архивов, снимков и кэша line-transfer. Другие каталоги серий и исходные архивы сохраняются.

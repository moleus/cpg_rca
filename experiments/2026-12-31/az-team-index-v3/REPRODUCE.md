# Как повторить проверку AZ

## Снимок и контроль целостности

Для проверки индекса достаточно Git и Python. Для полного повтора AZ использованы Linux x86-64, CPython 3.12.14, Git 2.56.1, GNU patch 2.8 и [версии пакетов](requirements.txt). Команды выполняются в Bash в новой папке. Обычный Python без `-O` нужен для проверок с `assert`.

```bash
set -euo pipefail
branch=research/rca-2026-12-31-az-team-index-v3
git clone --filter=blob:none --single-branch --no-tags --no-checkout \
  --branch "$branch" https://github.com/moleus/cpg_rca.git az-check
cd az-check
d=experiments/2026-12-31/az-team-index-v3
git checkout HEAD -- "$d"
git rev-parse HEAD
(cd "$d" && sha256sum -c SHA256SUMS)
python3 -B "$d/verify.py" --fetch --live
```

Сверьте выведенный SHA AZ с SHA публикации. `--fetch` загружает из личного форка объекты указанных ревизий и выбранные файлы. `--live` отдельно сверяет вершины веток. При сдвиге ветки проверка завершается с ошибкой. Для повторной проверки сохранённых ревизий без требования к текущим вершинам запустите `python3 -B "$d/verify.py"`. Частичный клон может догружать отсутствующие объекты при первом чтении.

[verify.py](verify.py) сверяет 37 записей, 265 SHA-256 файлов, внутренние SHA256SUMS десяти работ и поля 22 прежних записей с AE. Полные SHA зависимостей приведены в [реестре](SOURCES.md). Для ссылок проверяются имя форка, Git ref, объект коммита, путь, содержимое и номер строки начала инструкции. В отрицательном контроле подмена ожидаемого хеша README в памяти для AE, AC и AR каждый раз привела к отказу проверки. Отображение страниц в браузере не проверялось. Для AG используется исполняемая регрессия в следующем шаге.

## Два прохода через builder.py

Из корня того же клона, в той же оболочке выполните блок ниже. Временная папка должна находиться вне клона.

```bash
work=$(mktemp -d)
python3 -m venv "$work/venv"
py="$work/venv/bin/python"
"$py" -m pip install --only-binary=:all: -r "$d/requirements.txt"
"$py" -B "$d/replay.py" > "$work/actual.json"
cmp "$work/actual.json" "$d/results.json"
sha256sum "$work/actual.json"
```

[replay.py](replay.py) извлекает исключительно нужные файлы в новую временную папку. Для 22 порядков сверяет успешное применение с компиляцией Python или ожидаемую точку конфликта. Проверяет равенство исходников AC с результатом T и дельты. Затем запускает `python -B builder.py --services-dir fixture --service relay --output-dir out --flow-max-depth 5` в отдельном процессе для каждой конфигурации, во втором проходе в обратном порядке. Вход — сохранённый `results/export.dot` из AC (507 узлов и 1 885 рёбер). Сборка CPG сюда не входит.

* Для CLI задан `PYTHONHASHSEED=0`. У вариантов с числом 8 включён `--fsm-stack-depth 8`. Только в AT on обе переменные `CPG_RCA_RETURN_LOGS` и `CPG_RCA_PRINT_CONCAT` равны 1.
* Сверяются индексы сервиса и корней, успешность всех корней, числа методов в FLOW, состояний и переходов в FSM. SHA-256 набора вычислен от UTF-8 вывода `json.dumps(hashes, sort_keys=True)`, где ключ — путь относительно `out/`, значение — SHA-256 исходных байтов JSON. Временный абсолютный путь в файлы не попадает.
* Дополнительно в каждом проходе выполняются сохранённые тесты AC, проверки AK и AT и `verify.py` из AG. Последний вызывает прежний и исправленный `compare.py calls` на синтетическом примере, включая контроль пропавшей цели. Нужные исторические файлы прочитаны по версии old. Время исполнения не входит в сравнение.

## Независимый от Relay повтор AJ и AR

Из того же клона выполните следующий блок. Для AJ используется синтетический FLOW. AR читает опубликованные таблицы рангов из объектов Git, сверяет входные хеши и сравнивает вычисленные CSV с сохранёнными. Пересчёт не запускает обучение или исторические задачи.

```bash
repo="$PWD"
aj=experiments/2026-12-31/aj-fsm-context
ar=experiments/2026-12-31/ar-paired-historical-audit
git archive 2746e458b9f1a7a4dc51c2da739b23b6e6aee960 "$aj" | tar -xf - -C "$work"
git archive 530dfbb16b47e889134b2d63801b543c2fc09a90 "$ar" | tar -xf - -C "$work"
for seed in 0 1
do
  (cd "$work" && PYTHONHASHSEED=$seed "$py" -B "$aj/experiment.py" \
      --repo "$repo" --check --detail "words-$seed.jsonl" > "measured-$seed.json")
  cmp "$work/measured-$seed.json" "$work/$aj/results.json"
  (cd "$work/$ar"
   export GIT_DIR="$repo/.git" PYTHONHASHSEED=$seed
   "$py" -B audit.py --check
   "$py" -B -m unittest -v test_audit
   sha256sum -c SHA256SUMS)
done
cmp "$work/words-0.jsonl" "$work/words-1.jsonl"
sha256sum "$work/words-0.jsonl" "$work/$ar/pairs.csv"
```

В AZ получены SHA-256 `f1ab7ba53a191beb4e3af4e0320beb299e9e3ccd021b8e1f8007b1149992d868` для детализации AJ и `74164e6506096affb1ca43750178f460548ffbedd37e9c7c77446d7a53013271` для пар AR. Результаты обоих проходов совпали.

## Как повторить исходные работы

[Реестр](SOURCES.md) ведёт к точному блоку команд каждой публикации. Начинайте с отдельной копии и закреплённого SHA. Пример выбора AK из проверенного манифеста приведён ниже. Поменяйте `id` для другой работы. Код создаёт отдельное рабочее дерево Git, без изменений в основном клоне. Для AM сценарий из реестра сам создаёт клон. У него проверьте `git rev-parse HEAD` перед началом расчёта.

```bash
id=AK
read -r rev folder < <(python3 - "$d/manifest.json" "$id" <<'PY'
import json, sys
r = next(x for x in json.load(open(sys.argv[1]))["records"] if x["id"] == sys.argv[2])
print(r["commit"], r["directory"])
PY
)
target="$work/source-$id"
git worktree add --detach --no-checkout "$target" "$rev"
git -C "$target" checkout HEAD -- "$folder"
test "$(git -C "$target" rev-parse HEAD)" = "$rev"
cat "$target/$folder/README.md"
```

Папка работы — `"$target/$folder"`, корень — `"$target"`. Для AQ дополнительно выполните `git -C "$target" checkout HEAD -- builder.py src`, так как запуск проверяет состояние этих файлов. Сценарии с загрузками требуют доступных публичных дистрибутивов и чистых временных папок. Команды для полных сборок указаны в исходных инструкциях. При недоступности входа остановите соответствующий повтор и отметьте пропуск.

| Работа | Где начать и что подготовить | Запуск и проверка после подготовки из README |
|---|---|---|
| [AC](https://github.com/moleus/cpg_rca/blob/a1e10cbe2edeefa959b68ad527642ea126b542de/experiments/2026-12-31/ac-fixed-roots/README.md?plain=1#L62) | Папка работы, T и база. Для полной версии JDK 21, Scala CLI 1.20.0, Scala 3.9.0, Joern 4.0.722 | `python3 -B verify_delta.py`, затем `python3 -Bu reproduce.py /tmp/ac-full --full --suite` в новый каталог. Пять прежних тестов T на AC ожидаемо падают из-за изменённого контракта корней. |
| [AD](https://github.com/moleus/cpg_rca/blob/9a836ee63c1b1b822f5ffe0fe64665d1b8534f28/experiments/2026-12-31/ad-real-call-coverage/README.md?plain=1#L53) | Папка работы, база, OpenJDK 21.0.13, Commons CLI 1.5.0 sources и Joern CLI 4.0.722 | `"$work/venv/bin/python" -B run.py "$work" "$work/run"` сверяет метрики и выборку. |
| [AG](https://github.com/moleus/cpg_rca/blob/647fe9ae1f9b72d3c2282ed4c131b3b49dc55a93/experiments/2026-12-31/ag-comparator-patch/README.md?plain=1#L13) | Корень, версия old и пакеты AG | `.venv-ag/bin/python "$exp/verify.py"`, 12 тестов. |
| [AH](https://github.com/moleus/cpg_rca/blob/3fed99fd8ba45c0dee774f335ad544bf0c77df27/experiments/2026-12-31/ah-label-mapper/README.md?plain=1#L51) | Папка работы, дерево Q, AA и база для статической сверки | `python -B corpus.py \| cmp - synthetic.json`. Отдельно в README дан запуск четырёх фрагментов без исполнения Java. |
| [AJ](https://github.com/moleus/cpg_rca/blob/2746e458b9f1a7a4dc51c2da739b23b6e6aee960/experiments/2026-12-31/aj-fsm-context/README.md?plain=1#L85) | Папка работы, upstream, lab и probe | Блок AJ выше проверяет точные хеши. |
| [AK](https://github.com/moleus/cpg_rca/blob/1210d0d7efeb4789a5f687cd5c4dff14a41bbf25/experiments/2026-12-31/ak-ac-ad-integration/README.md?plain=1#L61) | Папка работы, AC, AD и входы AD, JDK с jdk.jdi | `bash run.sh "$scratch" "$scratch/run"`, затем `python3 -B verify.py results` для сохранённых данных. |
| [AL](https://github.com/moleus/cpg_rca/blob/47655e1719b3c5c4ddbc962c33f1ccae85c7ddc1/experiments/2026-12-31/al-dot-ingest-performance/README.md?plain=1#L49) | Папка работы, AD с родительским коммитом, файлы AD, GNU patch и taskset | `"$P" -B prepare.py "$work" "$work/study"`, из study — `P="$P" bash "$E/run.sh"`. Сравнить хеши, пересчитать медианы и проверить обратное применение. |
| [AM](https://github.com/moleus/cpg_rca/blob/ab3f30b6851f6d6cb396fccec42125b5fa999c3c/experiments/2026-12-31/am-comparator-real-oracle/README.md?plain=1#L52) | Новый каталог, версии old, late, fuzz, current, AG и V, JDK 21, два архива Joern | После `prepare.sh` и `oracle.py` выполнить `bash graphs.sh "$w" 478` и повторить с 722. Вывод `python3 -B measure.py "$w"` сравнить с `results.json`. |
| [AN](https://github.com/moleus/cpg_rca/blob/7358a24954217ebaa80404146d8a97a16328dfcc/experiments/2026-12-31/an-fsm-stack-prototype/README.md?plain=1#L87) | Папка работы, база, upstream, T, AC, AJ, инструменты AC | Два раза `"$py" -Bu reproduce.py` с разными каталогами, затем `"$py" -B repeat.py "$work/one" "$work/two"`. |
| [AO](https://github.com/moleus/cpg_rca/blob/e0bda5ad4d1c2ee6316c1121b54241b8d766c739/experiments/2026-12-31/ao-label-mapper-recheck/README.md?plain=1#L133) | Папка работы, AH, AA, B, J, Q, база, статические входы | После подготовки кэша выполнить `python -B repeat.py "$WORK/cache"`. Сверить поле results и хеши прогонов. |
| [AQ](https://github.com/moleus/cpg_rca/blob/841b37d38b0f02c9f8f0d7d2a8d9c4b7ce5e3762/experiments/2026-12-31/aq-classpath-coverage/README.md?plain=1#L61) | Корень, Corretto 21.0.13.1.2, Maven 3.9.9, Joern 4.0.722 | Из папки работы — `python3 run.py "$work/raw"` и `PYTHONHASHSEED=0 python3 score.py "$work/raw" "$work/counts"`. Сверить metrics.csv и pairs.csv. |
| [AR](https://github.com/moleus/cpg_rca/blob/530dfbb16b47e889134b2d63801b543c2fc09a90/experiments/2026-12-31/ar-paired-historical-audit/README.md?plain=1#L63) | Корень, ranks и protocol | Блок AR выше сверяет 4 CSV и запускает 7 тестов. |
| [AS](https://github.com/moleus/cpg_rca/blob/54b286c9096d377864438a04d2b20692364380b2/experiments/2026-12-31/as-label-mapper-recall/README.md?plain=1#L102) | Папка работы, AH, AO, B, J, Q и база | `"$PY" -B run.py` для синтетики. После подготовки статических файлов — `"$PY" -B run.py --ao "$W/cache"`, сравнить с results.json. |
| [AT](https://github.com/moleus/cpg_rca/blob/af0567478e20b8ab882e9cf8a4407af318e911e4/experiments/2026-12-31/at-log-visibility/README.md?plain=1#L47) | Папка работы, AC, AD и версии пакетов AK, входы AD | `bash prepare.sh "$scratch" "$scratch/lab"`, затем `bash run.sh "$scratch/lab"`. Для сохранённых агрегатов — `python3 -B verify.py results`. |

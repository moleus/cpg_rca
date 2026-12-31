# G · Какие отличия от upstream воспроизводятся

31 декабря 2026 года · [повтор](replay.py) · [измерения](results.json)

**Лучшее подтверждение пользы собственного слоя — конкретная ошибка возврата в FSM.** На одной и той же программе базовый RCA принимает невозможное слово `AXD`. Опция сохранения места вызова устраняет его. В отдельной реализации анализа Java число мини-программ с расхождениями относительно `javac` упало с 15 до 0 из 16. Оба результата относятся к известным синтетическим регрессиям. Независимого выигрыша по локализации реальных сбоев из них вывести нельзя.

**Почему прежние 100% покрытия вызовов требуют оговорки.** В [compare.py, строки 115–132](https://github.com/moleus/cpg_rca/blob/a420a295b51645721ddcfb84da61d83941045bf5/research/flow/joern/compare.py#L115-L132) для обеих систем оставляют ребро при `graph.can_call(*e) or not bench.through_test(x, *e)`. Первое условие использует ответ собственного графа. [Второе](https://github.com/moleus/cpg_rca/blob/a420a295b51645721ddcfb84da61d83941045bf5/research/flow/bench.py) пытается распознать пропущенные регистратором промежуточные вызовы и тоже обращается к графу. Возможен отбор в пользу своей системы. Размер эффекта без исходной трассы неизвестен. Для Joern также есть отдельное сопоставление по файлу, имени и строке, с обходом до четырёх рёбер через несопоставленные методы.

## Что именно сравнивали

В качестве источников использованы только публичный форк `moleus/cpg_rca` и общедоступные пакеты. Ссылки ведут на зафиксированные файлы форка. **Повтор** означает запуск на этой машине. **Архив** означает повторный подсчёт или сверку опубликованных таблиц. **Отчёт** означает, что исходный большой запуск здесь не повторяли.

| Где искать | Встроенная возможность | Что добавлено в эксперименте и что осталось неизвестным |
|---|---|---|
| [master · f8bb418](https://github.com/moleus/cpg_rca/tree/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8) и [rca/review-base-a8b8ab1](https://github.com/moleus/cpg_rca/tree/a8b8ab1e203583dc11d686ac53a4e0bba29af1c9) | Родитель форка по метаданным — `ch4t5ky/cpg_rca`. В master уже есть чтение Joern DOT, шаблоны, FLOW, FSM и сопоставление логов. Декабрьский [аудит](https://github.com/moleus/cpg_rca/blob/11497cc85ce5751456bba271dee7a38aa217fef9/docs/research/2026-12-10-upstream-audit.md) использует снимок upstream от 30 ноября `a8b8ab1`. | Снимок на четыре коммита впереди master, включая межпроцедурную FSM (#11) и опыт FlexFringe (#12). В `src/offline` и `src/online` изменены только `flow.py` и `finite_state_machine.py`, +513/−61 строк. Текущая вершина внешнего upstream не проверялась. |
| [research/exp-lab-2026-12-11 · 11497cc](https://github.com/moleus/cpg_rca/blob/11497cc85ce5751456bba271dee7a38aa217fef9/docs/research/2026-12-10-fsm-contexts.md) | У upstream уже есть переход в вызываемые методы. | По сравнению с `a8b8ab1` в этих двух каталогах 13 изменённых файлов, +1 286/−159 строк. В том числе опциональная `src/offline/callsite_fsm.py`, `joern_dot.py` и отдельная логика `src/online/service_ranking.py`. **Архив** RetryService даёт 80/80 допустимых трасс и отклоняет 5/6 недопустимых. Это проверка языка трасс. |
| [experiment/native-overlay-stages · d2e3e33](https://github.com/moleus/cpg_rca/blob/d2e3e334efadac65b56b60ba645246fc74127e4e/docs/research/native-overlay-stages.md) и [experiment/cpg-edge-projection · e5815b0](https://github.com/moleus/cpg_rca/blob/e5815b0e2378dcb2eeeaa7d68726d03efdd2a5e2/docs/research/cpg-edge-projection.md) | Joern `4.0.689` даёт AST и проходы `base → controlflow → typerel → callgraph → dataflowOss`, включая CFG, CDG и REACHING_DEF. | `eval/apply_native_overlay.sc` управляет встроенными проходами. Проекция DOT в NetworkX 3.6.1 сохраняет порядок соседей и шесть видов рёбер. Детектор входов читает CONTAINS и METHOD_FULL_NAME. Прямые CALL нужны самому проходу dataflow. Эквивалентность произвольных запросов не проверена. |
| [experiment/java-frontend-comparison · bb44e98](https://github.com/moleus/cpg_rca/blob/bb44e9878330d9efad0c79b4844b8104e2bc1c2e/eval/JAVA_FRONTEND_COMPARISON.md) | `javasrc2cpg` и `jimple2cpg` входят в Joern `4.0.689`. SHA-256 дистрибутива `c13f0b6adbb1ea2fbf94c046e42ae023394f150f855ca6ca19ef20e20a1805b0`. | Исторический A/B менял два JAR JavaParser Core и Symbol Solver 3.28.0 → 3.28.2 и classpath изолированной копии. Патч Scala для lambda не применяли. [Архив](https://github.com/moleus/cpg_rca/blob/11497cc85ce5751456bba271dee7a38aa217fef9/docs/research/2026-11-22-actions.md) в обоих source-вариантах даёт 0 CALL для yield, 0 внутренних методов для enum. Jimple даёт 4 и 36 CALL соответственно. Полнота CFG неизвестна. |
| [research/rca-compiler-2026-12-25 · a031fee](https://github.com/moleus/cpg_rca/blob/a031fee55ac8b3341fe2780ed49df7862180b4d3/research/flow/PROTOCOL.md) | В декабрьском сравнении использован **Joern 4.0.478**, другая версия. В `research/flow/joern/graph.sc` извлекаются `callee(NoResolve)` и METHOD_REF. | `slice.sc` над встроенным `reachableBy` добавляет обход условий и вызывающих методов, глубина 8, до 10 раундов. Собственный анализ на tree-sitter 0.25.2 и tree-sitter-java 0.23.5 реализован в `research/scale/{javafacts,snapshot}.py` и `research/flow/{flowfacts,flowgraph,prune}.py`. Это отдельный граф. |
| [feature/java-source-graph · 3f0a4a8](https://github.com/moleus/cpg_rca/blob/3f0a4a8fe5ca362a0df15edc44946ff09bd186e4/README.md#from-a-log-line-to-the-cause-for-java-sources) | В этой ветке, как и в архивных ветках compiler и Atlas, `src/offline` и `src/online` совпадают с master. | `src/javagraph` добавляет 25 файлов Python, 7 243 строки, таблицу JDK и модель. Извлечение из исходников, разрешение перегрузок, отсечение и LightGBM 4.6.0 работают отдельно от Joern. CLI `examples/shop` здесь не измерялся. |
| [research/rca-graph-atlas-2026-12-19 · 074ed5a](https://github.com/moleus/cpg_rca/blob/074ed5a9a4382dd6dc8c2a877e05e4d52c909691/research/graph-atlas/sites77.md) | В `research/graph-atlas/whole/Whole.java` используется API `javac`. | Собственные посетители Whole, Coverage, VariableCoverage, разметка рёбер и расстояния. Для части Drill исторически применялась [локальная правка сканера JDK 21.0.13+9](https://github.com/moleus/cpg_rca/blob/074ed5a9a4382dd6dc8c2a877e05e4d52c909691/research/graph-atlas/whole/MASS-PARSER-REPLAY.md). Здесь JDK без этой правки. |

### Сколько даёт сравнение с Joern по прошлым отчётам

* [Протокол и итог на 34 ошибках](https://github.com/moleus/cpg_rca/blob/a420a295b51645721ddcfb84da61d83941045bf5/research/flow/PROTOCOL.md) сообщают 7 167/7 838 явно записанных вызовов и 5/138 неявных у Joern, все оставленные вызовы у своей реализации. Код дорабатывали на тех же примерах. Для 112 программ из 141 причины достигнуты 83 по данным, 90 с условиями, 139 своим графом. Из 114 посторонних методов захвачены 38, 41 и 10. Старые подсчёты 6, 30 и 35 отозваны из-за ошибок запроса.
* [JCG](https://github.com/moleus/cpg_rca/blob/a031fee55ac8b3341fe2780ed49df7862180b4d3/research/flow/joern/JCG_RESULT.txt) закреплён на `4737aac8c2652acded1c4505961b6af52d06ceeb`. После [проверки достижимости](https://github.com/moleus/cpg_rca/blob/4ca5d1e57bcf8145f8e28bf5659f7f61c3f5612c/research/flow/joern/jcg.py#L78-L104) первый собственный граф даёт 70/111 ожидаемых и 2/13 запрещённых вызовов, Joern 42/111 и 5/13. Поздние 104/111 и 4/13 получены уже после доработок. Из 112 программ оценена 101 с доступными ожидаемыми целями. Код сравнивает достижимость разными способами — через собственную `prune.possible` и замыкание рёбер Joern. В протоколе исходная ревизия `a420a29`, в итоговом файле `43f3912`. В обеих ревизиях версии `flowgraph.py`, `flowfacts.py`, `prune.py`, `javafacts.py` и `snapshot.py` совпадают. Набор JCG не запускался.

## Что повторено локально

| Проверка и исходные файлы | Наблюдение |
|---|---|
| [FSM](https://github.com/moleus/cpg_rca/blob/11497cc85ce5751456bba271dee7a38aa217fef9/tests/test_fsm_callsite_context.py#L64-L100) · `tests/test_fsm_callsite_context.py` | Прошли 20 тестов. Отдельно проверены все 5 461 слова длины 0–6 над четырьмя символами в каждом режиме. `a8b8ab1` и `11497cc` по умолчанию принимают `AXD` и `AXBXD`. С `callsite_context=True` остаётся только `AXBXD`. Пример построен сразу из FLOW. Извлечение DOT здесь не проверяется. |
| [Два минимальных файла](https://github.com/moleus/cpg_rca/blob/bb44e9878330d9efad0c79b4844b8104e2bc1c2e/docs/research/2026-11-22-opensearch.md) · `eval/fixtures/java/YieldRepro.java`, `enum_lambda/EnumLambdaRepro.java`, `eval/CheckJavaParser.java` | Использованы JAR Core из Maven Central. Из 16 комбинаций только yield при 3.28.0 и JAVA_25 дал одну неразобранную инструкцию. 3.28.2 устраняет её. BLEEDING_EDGE означает JAVA_24 и JAVA_26 соответственно. В байткоде JDK 21 есть `lxor` и `iadd`. Полный Joern здесь не запускался. |
| [16 примеров](https://github.com/moleus/cpg_rca/blob/a031fee55ac8b3341fe2780ed49df7862180b4d3/research/flow/javac/README.md#L45-L77) · `research/flow/javac/defects/*` | Один и тот же `check.py`, `Dump.java` и 18 файлов примеров из `33d7729` для двух графов `075fb13 → 33d7729`. Компилятор не запускает прикладной код. Все 16 выгрузок javac совпали побайтово, ошибок компилятора 0. Сопоставлены 23 → 24 из 24 вызовов. Потеря хотя бы одного тела 8 → 0, невозможная цель 7 → 0, библиотечный вызов принят за проектный 5 → 0. Категории пересекаются. На уровне программ 15 улучшений, 0 регрессий, 1 без изменения. |
| [Контроль версии](https://github.com/moleus/cpg_rca/commit/611a5a0049adf16d59147c3b96868ed3cbddffb6) и [research/rca-constructs-2026-12-25 · d304e31](https://github.com/moleus/cpg_rca/blob/d304e31ef9c11ba98d684e53ecb4046dc5869827/research/flow/CONSTRUCTS.md) | `static_import_field` ещё теряет владельца на `b34e58f`. В `075fb13` уже входит исправление `611a5a0`. Документ описывает 266 программ, в дереве `d304e31` 495 файлов `cases/*/case.json`. Отдельные учебные случаи №76/77 не связаны с Atlas. На `33d7729` срез `76_write_after_the_log` захватывает лишнюю запись после лога, `77_work_queue_loop` находит обе причины без лишнего метода. |

## Совместная проверка №76 и №77

В [№76](https://github.com/moleus/cpg_rca/blob/074ed5a9a4382dd6dc8c2a877e05e4d52c909691/research/graph-atlas/whole/DRIFT76.md) шесть пар `whole/DriftProbe.java` совпали с архивом. `whole.audit_drift76` восстановил пять CSV побайтово по 228 отчётам, 3 159 772 кандидатам и 1 027 изменённым методам. `whole/replay76.py` записывает прогнозы до присоединения меток, сохраняет первые шесть мест и ставит ничью на худшее место. Правила выбраны после разбора 41 промаха. Источники относятся к родителю исправления, доступность такой ревизии в момент сигнала здесь не установлена.

В [№77](https://github.com/moleus/cpg_rca/blob/074ed5a9a4382dd6dc8c2a877e05e4d52c909691/research/graph-atlas/sites77.md) прошли 18 проверок `atlas/sites77.t`. На 1 964 родителях из 132 086 761 явного вызова или создания объекта пропущено 398 530. У 41 разобранного отчёта 826 пропусков в 16 графах, отдельно 672 291 посещение с неопределённым связыванием.

**Новая сверка.** Соединили `whole/results/drift76/{*-cases.csv,*-receipts.csv,audit/evidence.csv}` и `results/visits77.csv`. Проверены уникальность отчёта, волна, хеш графа, число правок, ранги и размер пула по соответствующим таблицам. Успех — хотя бы одна прямая правка в десятке.

| Подгруппа | N | База → №76 | Выигрыш / потеря |
|---|---:|---:|---:|
| Все трудные | 145 | 44 → 49 | 5 / 0 |
| Подсказали правила | 41 | 0 → 5 | 5 / 0 |
| Из них пропущены посещения | 16 | 0 → 1 | 1 / 0 |
| Из них посещения полные | 25 | 0 → 4 | 4 / 0 |
| Остальные трудные | 104 | 44 → 44 | 0 / 0 |

Все пять выигрышей оказались на первом доступном для повышения месте 7. Четыре из пяти произошли без пропусков посещения. Это пересечение двух диагностик на известных данных. Для эффекта исправленного посетителя нужны парные графы. В `074ed5a` есть `whole/Inventory77.java`, `whole/repair77.py` и план 13 сравнений с тремя контролями. Итоговые таблицы сравнения путей в проверенном дереве не найдены. Графы заново не строились.

## Сверка веток 31 декабря

Все пять коммитов непосредственно после `f8bb418`, каждая ветка меняет только свою папку `experiments/2026-12-31/`. Имена веток имеют префикс `research/rca-2026-12-31-`. Счётчики относятся к разным задачам и знаменателям.

| Ветка и источник проверки | Результат и граница вывода |
|---|---|
| [a-data · 2450812](https://github.com/moleus/cpg_rca/tree/24508128c615da803a759eb9a8f3ab06d6307cc9/experiments/2026-12-31/a-data) · `results.json` | Gson, javac, текст со стеком против добавления PageRank. По рангам Top-10 5 → 5 из 10, 0/0. Совпало 10 типов ошибок с поздними тестами, со своими старыми тестами 0/10. Строгой оценки по ранним сигналам нет. |
| [b-recall · b5c2b13](https://github.com/moleus/cpg_rca/tree/b5c2b1388d312e16b798d3a7bc7eb018d737c756/experiments/2026-12-31/b-recall) · оба `paired.csv` | Commons, исходные поля Jira, Tree-sitter, текстовые якоря. Бюджет 50. Top-10 28 → 31 из 41, 3/0. Recall@50 33 → 35, 2/0, без случаев вставки 22 → 22 из 26. На других проектах оба показателя 10 → 10 из 13, 0/0. Родитель фикса мог появиться позже заявки. |
| [c-edges · 564b5e1](https://github.com/moleus/cpg_rca/tree/564b5e1d671d164bb40c04622d97ff604a47c172/experiments/2026-12-31/c-edges) · `reference.json` | C1, синтетика, 24 сценария, 72 запроса, javac, бюджет 12. Сверена арифметика Top-5 45 → 56, 11/0 при смене состава и 45 → 45, 0/0 на фиксированном пуле. Цель — исполненный метод. |
| [d-null · 877aed9](https://github.com/moleus/cpg_rca/tree/877aed980468367069ab1e627e43713f18fa8a1c/experiments/2026-12-31/d-null) · `results/{summary,null_hits}.json` | Calcite, ранее отобранные 31 отчёт, код до заявки по протоколу. На M5 Top-10 текст 10, степень 8, граф 9, граф против текста 2/3. Пересчитаны хвосты и Холм по шести проверкам. 34/399 не хуже графа, p=0,0875, после Холма 0,35. Исходный архив не использовался. |
| [f-harness · 6a14e8b](https://github.com/moleus/cpg_rca/tree/6a14e8b16b9bea7a99238a123b535d9eab0d0650/experiments/2026-12-31/f-harness) · `reference/outcomes.jsonl` | Синтетика, javac, пул до 20, 7 локализуемых из 10 тестовых, промах вне пула сохранён. Top-10 5 → 5, 1/1. Три семейства. |

Проверка агрегатов не доказывает независимость отбора, реальную дату заморозки кода, отсутствие подсказок в исходном тексте или причинную роль исправленного метода. Новых прогнозов по историческим меткам не делали.

## Один следующий эксперимент

**Меняет ли источник рёбер Recall@50 на новых реальных отчётах?** Заморозить до сбора меток три варианта на одном индексе методов. В первом оставить 50 результатов BM25. В двух других оставить первые 49 и выделить последнее место первому новому соседу из прямых вызовов трёх лучших методов соответственно по Joern 4.0.478 и собственному графу `33d7729`. Порядок соседей по BM25 с единым разрешением ничьих. При отсутствии соседа или ошибке разбора сохранить исходный список и зарегистрировать причину. Единая таблица соответствия методов не зависит от ответов графов.

Взять первые по времени случаи из новых семейств после заранее заданной границы. Только исходное сообщение и подтверждённая версия до сообщения, без имён поздних тестов и данных фикса. Сохранить хеши всех списков до независимой разметки причин. Основная пара — собственный граф против Joern. Считать входы, вытеснения, промахи обоих, долю недоступных целей и интервалы по семействам. Не исключать наблюдение по признаку `can_call`. Так один эксперимент отделит переносимость дополнительного кандидата от эффекта ранжирования и отбора эталонных рёбер.

## Воспроизведение

Linux x86-64, Python 3.12.14, Git 2.56.1, OpenJDK 21.0.13 с модулями compiler и jdeps, Perl 5.40.1 с `prove`. Отдельный каталог. Git с частичной загрузкой читает только указанные файлы, для первого запуска нужна сеть. Сценарий работает без ключей, GitHub Actions, полного Joern, сборки приложений или архивов инцидентов.

```bash
set -eu
branch=research/rca-2026-12-31-g-upstream-audit
path=experiments/2026-12-31/g-upstream-audit
git clone --filter=blob:none --single-branch --branch "$branch" --no-tags \
    --no-checkout --depth=1 https://github.com/moleus/cpg_rca.git g-check
cd g-check
git checkout HEAD -- "$path"
git fetch --depth=1 --no-tags --filter=blob:none origin $(python3 -B "$path/replay.py" --pins)
cd "$path"
python3 -B replay.py --check results.json > /dev/null

python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: numpy==2.3.5 tree-sitter==0.25.2 \
    tree-sitter-java==0.23.5 networkx==3.6.1 pytest==8.4.2
mkdir jars
for v in 3.28.0 3.28.2; do
    f=javaparser-core-$v.jar
    curl -fsSL "https://repo.maven.apache.org/maven2/com/github/javaparser/javaparser-core/$v/$f" -o "jars/$f"
done
.venv/bin/python -B replay.py --jars jars --check results.json > measured.json
cmp results.json measured.json
```

Без `--jars` проверяются только таблицы `atlas`, `lab` и `wave31`. Полный режим сверяет SHA-256 двух JAR до загрузки в JVM. Временные каталоги и кеши разделены. Основные команды из прежних опытов внутри соответствующих каталогов приведены ниже. В общем рабочем каталоге `java eval/JdkTool.java javac` и `java eval/JdkTool.java javap` вызывают модули JDK. Отдельных исполняемых файлов этих инструментов в окружении не было.

```bash
python -m pytest tests/test_fsm_callsite_context.py -q
java -cp "$jar" eval/CheckJavaParser.java eval/fixtures/java/YieldRepro.java
java -cp "$jar" eval/CheckJavaParser.java eval/fixtures/java/enum_lambda/EnumLambdaRepro.java
python -B check.py defects OUT                    # research/flow/javac
python -B check_cases.py 76_ 77_                 # research/flow
java eval/JdkTool.java javac -proc:none -d classes whole/DriftProbe.java
java -cp classes DriftProbe
python -Bm whole.audit_drift76                   # research/graph-atlas
prove atlas/sites77.t
```

Результаты содержат только сводные показатели, результаты синтетических примеров и контрольные суммы. Все SHA для автоматического повтора печатает `python3 -B replay.py --pins`.

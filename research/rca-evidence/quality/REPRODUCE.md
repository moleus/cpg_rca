# Как проверить исследование качества

## Готовые данные без сети

Сохраните структуру `rca-evidence`, включая соседние каталоги `apache`, `deep` и `ob`. Ниже рабочий каталог — `quality`. Использован Linux, Python 3.12 без оптимизации. Для этого блока достаточно стандартной библиотеки, Git и внешняя сеть не нужны. В `quality.html` таблицы встроены в страницу. Ссылки на Jira, исходники и публичные запуски открываются через интернет.

```bash
sha256sum -c SHA256SUMS
python -S check.py
(cd jira && python -S report.py && python -S votes.py)
python -S rpc/summarize.py | diff -u rpc/results.txt -
python -S rpc/windows.py | diff -u rpc/windows.txt -
python -S rpc/collisions.py | diff -u rpc/collisions.txt -
python -S rpc/currency.py | diff -u rpc/currency.txt -
python -S attachments/evaluate.py | diff -u attachments/results.txt -
python -S attachments/alignment.py | diff -u attachments/alignment.txt -
python -S live/measure.py | diff -u live/result.txt -
python -S live/repeat.py | diff -u live/repeated.txt -
python -S index.py
python -S dashboard.py
sha256sum -c SHA256SUMS
```

[check.py](check.py) сопоставляет ключи, счётчики и ранги из нескольких стадий. При проверке отчёта сравнивает все встроенные строки с исходными таблицами. [Проверка Jira](jira/METHODS.md) дополнительно воспроизводит голоса за файлы из сохранённых признаков. Воспроизведение интервалов требует NumPy. Второй блок пересчитывает статистику только по таблицам, файлы журналов ему не нужны.

```bash
python -m pip install numpy==2.3.5
export OPENBLAS_NUM_THREADS=1
python rpc/summarize.py --run
python interactions.py --run
python jira_stats.py
sha256sum -c SHA256SUMS
```

## От первичных выгрузок

Выполняйте в отдельной копии. Источники и рабочие каталоги могут занять десятки гигабайт. В публичной копии нет сырых сообщений, полных идентификаторов запросов, содержимого вложений и имён пользователей. Для свежего пересчёта создайте пустые каталоги вне Git с ограниченным доступом. Согласуйте пути с [общей инструкцией](../deep/README.md).

### RCAEval

Нужны curl, DuckDB 2.0.1 и NumPy 2.3.5. Воспроизводится проекция старой модели из [ob](../ob/README.md), копии архива 1 482 задач для этого не требуется. Используются [версии и хеши всех журналов](../deep/rpc/all_logs.csv) и трасс [Online Boutique](../deep/rpc/traces.csv) и [Train Ticket](../deep/rpc/train.csv). Соответствие исходной таблицы проверяется при чтении, [схема RPC](../ob/stress.py) привязана к коммиту и SHA-256. Скачивание примерно 3,2 ГБ Parquet и потоковая проверка 4 462 049 390 байт Figshare. Оставшиеся сжатые CSV занимают около 1,3 ГБ.

```bash
export RCA_EVAL=/tmp/replay RCA_QUALITY=/tmp/quality OPENBLAS_NUM_THREADS=1
python -m pip install duckdb==2.0.1 numpy==2.3.5
python rpc/figshare.py
cat "$RCA_QUALITY/fig/verified"
python rpc/compare_raw.py --run > rpc/raw.txt
python rpc/coverage.py --run > rpc/coverage.txt
python rpc/clockcheck.py --run > rpc/clock.txt
python rpc/loss.py
python rpc/windows.py --run > rpc/windows.txt
python rpc/collisions.py --run > rpc/collisions.txt
python rpc/currency.py --run > rpc/currency.txt
python rpc/summarize.py --run > rpc/results.txt
python interactions.py --run
```

[Файл 71725531](https://ndownloader.figshare.com/files/71725531) читается как gzip с tar. MD5 издателя `53bcd2afeec448b9bc7d8ffe9c3f9fd4`, измеренный SHA-256 `ab41dbc65701395363246be92c4a9355bb27460a6895f6834d907812fd295404`. Сверяем поля после разбора CSV в порядке записей. `timestamp` в логах имеет секундную точность, `startTime` и `duration` в трассах выражены в микросекундах. Связь между источниками проверяется отдельно по каждому запуску. При подсчёте покрытия приводим имена сервисов в трассах к нижнему регистру и `frontendservice` к `frontend`. У Sock Shop в этом сравнении нет парных трасс.

### Apache

Подготовьте версии Jira, деревья родителей и прежние массивы извлечённых строк по инструкциям [Deep](../deep/README.md) и [Fresh](../deep/fresh/README.md). Ручная проверка текущего сайта не заменяет сверку хешей на момент выгрузки. Сначала выполните [восстановление исходных таблиц Jira](jira/METHODS.md). Вложения требуют также Git с историей репозиториев и g++ с C++17. Для поиска используются `/tmp/apache`, `/tmp/validation`, `/tmp/fresh`, файлы `/tmp/deep/logs.json` и `/tmp/fresh/work/logs.json`. Манифест хешей принятых вложений находится в [sources.csv](attachments/sources.csv). Сохраните его для сравнения до нового скачивания. Содержание Jira со временем меняется.

```bash
python attachments/meta.py
python attachments/acquire.py
python attachments/evaluate.py --run > attachments/results.txt
python attachments/alignment.py --run > attachments/alignment.txt
python jira_stats.py
python index.py
python dashboard.py
python check.py
```

[Индекс](index.py) объединяет 4 791 запись [Deep](../deep/catalog.csv) с 374 записями зафиксированной [таблицы Atlas](https://github.com/moleus/cpg_rca/blob/728b1793b825bf59f9fe8bef6af4d35931a4e85c/research/graph-atlas/results/next-pairs.csv). Включение в каталог не означает участие в расчётах рангов. Данные Atlas не использовались для выбора фильтров или проверки качества на новых проектах.

### Контролируемый запуск Go

Нужны curl, tar, Go 1.23.12 и скачивание модулей. Использованы зафиксированные на одном коммите middleware и обработчики Product Catalog. В frontend подставлен HTTP-обработчик с предсказуемыми статусами и задержками. Product Catalog запускает обработчики через gRPC в памяти процесса. Тесты не воспроизводят Kubernetes авторов или путь через их сборщик. Сохраните предыдущие результаты до запуска. Порядок завершения реальных запросов зависит от планировщика, число попаданий FIFO может измениться. Поэтому фиксированные числа в `check.py` относятся к опубликованным испытаниям.

```bash
bash live/run.sh
python live/measure.py --run > live/result.txt
bash live/repeat.sh > live/repeated.txt
bash live/catalog.sh
```

Первый опыт входит в пять повторов. В [trials.csv](live/trials.csv) номера старта и завершения заменяют фактический ключ. Они нужны для проверки соответствия. Алгоритмы очереди и стека видят только порядок начал и окончаний. Полный JSON остаётся в закрытом каталоге `$RCA_QUALITY/local`.

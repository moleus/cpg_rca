# RCA evidence · второй этап

См. PROTOCOL.md, COORDINATION.md, STATUS.md. Совместимость с предыдущим корпусом 4c10f7b. Запуск из research/rca-evidence/deep на Linux, Python 3.12, git и g++ 17. По умолчанию локальные кеши /tmp/apache и /tmp/validation из предыдущего этапа. Для получения текущих описаний Jira нужен также fetch.py каждого среза. Проверить совпадение SHA полей с опубликованными. Дрейф Jira запрещает автоматическую подмену входов. При необходимости использовать переменные RCA_HIVE, RCA_HADOOP, RCA_HBASE, RCA_CASSANDRA (пути к кешам с репозиториями и trees), RCA_DEEP (путь к временному каталогу, по умолчанию /tmp/deep).

    python -m pip install -r requirements.txt
    python inputs.py
    WORKERS=4 python index_java.py hive hadoop cassandra hbase
    python labels.py
    python revisions.py --fetch
    python views.py
    g++ -O3 -std=c++17 lex.cpp -o /tmp/deep/lex
    cd /tmp/deep
    ./lex /tmp/apache views.tsv first.tsv
    ./lex /tmp/validation views.tsv test.tsv

Локальные SQLite-кеши индексатора возобновляемые. При смене кода извлечения использовать новый каталог. Запрещено публиковать raw_queries, текст журнала, описание пользователя, кэш истории и деревья исходников из временных папок. CSV с именами задач в этой ветке содержат показатели и фильтры. Новое исследование не читает статусы или патчи в ранжировании. Скрипты подготовки и оценки отдельно обращаются к меткам.

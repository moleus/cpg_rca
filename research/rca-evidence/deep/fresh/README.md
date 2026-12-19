# Шесть дополнительных проектов Apache

См. [план](PLAN.md), [итог](confirm.txt) и [критерии первого набора](../../apache/README.md). Публичные Bug со статусом разрешения Fixed по состоянию выгрузки. 20 696 ключей в issues.csv, 9 375 строгих пар в links.csv при strict=1, среди них 1 229 с обычными логами. В targets.csv пути изменённых старых файлов. Для анализа журналов [cases.csv](cases.csv) содержит 1 114 задач. Из анализа исключены [115 пересечений](removed.csv) с предыдущими данными. У более поздней волны Atlas 653 совпадения, см. [сверку](../COORDINATION.md).

## Полное извлечение из исходников

Работать в отдельной копии. Внешние зависимости и общий порядок описаны [выше](../README.md). Из deep/fresh выполнить в Bash следующие команды. Встроенный в catalog.py список голов Git — [heads.json](heads.json). Скрипт читает два опубликованных архива Atlas 65e4688 только для сверки пересечений.

```bash
export RCA_NEW=/tmp/fresh
mkdir -p "$RCA_NEW"
python fetch_all.py "$RCA_NEW"
for repo in ozone activemq accumulo storm nifi ignite
do
    git clone --single-branch --no-checkout "https://github.com/apache/$repo.git" "$RCA_NEW/$repo"
done
python catalog.py "$RCA_NEW"
python bootstrap.py
WORKERS=3 python extract.py
python lexical.py
python confirm.py --run
python edits.py --fetch
```

Без --build берутся опубликованные метаданные Jira и соответствия фиксам. Для нового среза каталог можно перестроить с --build. Исходная проверка откажется работать при изменении нужных полей. bootstrap.py начинает новую обработку журнала до извлечения истории. Повторный запуск требует повторить и edits.py. После этого вернуться в deep, где RCA_SCOPE=fresh выбирает именно эту выборку. Офлайн-проверка по признакам не требует Jira, Git и повторной индексации.

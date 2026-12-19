# Когда вызов приводит к точному методу

На [1 114 задачах Fresh](../fresh/exact_methods.csv) подсказка `flow` дала **5 выигрышей и 6 потерь** в Top-10 относительно `named`. Здесь цель — изменённый метод в родительской версии патча. База `named` ищет по тексту декларации с добавлением имён типа и метода. К первым семи результатам добавляется до трёх подсказок. Для `flow` они получены из аргументов записи журнала и условий, от которых эта запись зависит.

У трёх выигрышей путь проходит через условие (AMQ-9430, STORM-3551, NIFI-2605), у двух через вызов прямо в аргументе (AMQ-7012, STORM-3436). Во всех пяти задачах как минимум один изменённый метод находится в файле найденной точки печати. Это же выполняется для двух выигрышей на [остальных 2 242 задачах](../exact_methods.csv). В STORM-3436 поднят метод другого файла, но патч меняет и саму точку. [Все 11 расхождений Fresh](flow_paths.csv) проверены по исходным версиям и патчам.

## Три примера

**AMQ-7012. Аргумент.** Оба изменённых метода за пределами сохранённой тридцатки `named`. В [ProtocolConverter.handleException, строка 286](https://github.com/apache/activemq/blob/9abbe826ecc47596fb43fd42e094d403c56b158d/activemq-stomp/src/main/java/org/apache/activemq/transport/stomp/ProtocolConverter.java#L282-L287) результат [safeGetAction](https://github.com/apache/activemq/blob/9abbe826ecc47596fb43fd42e094d403c56b158d/activemq-stomp/src/main/java/org/apache/activemq/transport/stomp/ProtocolConverter.java#L1014-L1041) передаётся прямо в логгер. У `flow` этот метод восьмой. [Патч](https://github.com/apache/activemq/commit/5fb470478f8511619ddf9f0725ce000756536843) меняет и формирование диагностического текста, и разбор команд на строках 260–262. Засчитано попадание во вспомогательный метод диагностики. Даже контроль `all` здесь пропускает этот метод, поскольку [исключает вложенные в запись вызовы](../slice_java.py).

**AMQ-9430. Условие.** В [applyModifications](https://github.com/apache/activemq/blob/78d95552338db1be2b95fc5c2fdd4eae8d045458/activemq-runtime-config/src/main/java/org/apache/activemq/plugin/RuntimeConfigurationBroker.java#L140-L151) ветвь на строке 149 зависит от переменной `changed` на 142. Её значение присваивается на 141 вызовом [loadConfiguration](https://github.com/apache/activemq/blob/78d95552338db1be2b95fc5c2fdd4eae8d045458/activemq-runtime-config/src/main/java/org/apache/activemq/plugin/RuntimeConfigurationBroker.java#L172-L218). [Исправлена](https://github.com/apache/activemq/commit/1e314d8dfc0242e56762954f5397a5299eb2a36e) инициализация JAXB на строке 176. Это единственный изменённый метод. Ранг улучшился с 16 до 8. Поиск по предыдущим вызовам даёт 9, приоритет методов файла логгера даёт 8. Само попадание в ветвь допускает несколько объяснений, включая отсутствие изменений конфигурации.

**NIFI-12766. Ошибка разрешения имени.** [Строка 679](https://github.com/apache/nifi/blob/6243d00158ee286643c83d4d78655a1881d96afd/nifi-nar-bundles/nifi-framework-bundle/nifi-framework/nifi-framework-components/src/main/java/org/apache/nifi/controller/service/StandardControllerServiceNode.java#L673-L680) использует `cause`, определённую через `e.getCause()` на 676. Получатель — исключение. [Резервный поиск](../routing.py) по имени и числу аргументов нашёл [интерфейс](https://github.com/apache/nifi/blob/6243d00158ee286643c83d4d78655a1881d96afd/nifi-nar-bundles/nifi-framework-bundle/nifi-framework/nifi-framework-core/src/main/java/org/apache/nifi/controller/GarbageCollectionEvent.java#L21-L26) и [реализацию](https://github.com/apache/nifi/blob/6243d00158ee286643c83d4d78655a1881d96afd/nifi-nar-bundles/nifi-framework-bundle/nifi-framework/nifi-framework-core/src/main/java/org/apache/nifi/controller/StandardGarbageCollectionEvent.java#L53-L56) события сборки мусора. Оба возвращают String. Они заняли два места, вытеснив [изменённый метод настройки AWS](https://github.com/apache/nifi/blob/6243d00158ee286643c83d4d78655a1881d96afd/nifi-nar-bundles/nifi-aws-bundle/nifi-aws-processors/src/main/java/org/apache/nifi/processors/aws/credentials/provider/factory/strategies/AssumeRoleCredentialsStrategy.java#L179-L187) с 10 на 12. [Патч](https://github.com/apache/nifi/commit/9ba68edb5fc39fb63fb745f81fac1f2030f761e0) меняет выбор региона при явном адресе сервиса. Фильтр по наличию тела возвращает ранг 11, требование совпадения имени типа (`typed_flow`) — 10.

## Одинаковый состав кандидатов

[Индекс BM25](../method_lex.cpp) принимает только декларации, оканчивающиеся на `}`. В [исходном сравнении](../method_test.py) среди подсказок встречаются и декларации без тела. На Fresh хотя бы одно такое предложение в Top-10 встречается у 143 задач для `flow` и 286 для `nearest`. К примеру, в AMQ-3434 [isExpired](https://github.com/apache/activemq/blob/24cd2b3f2902242fc8b62bdcaf098405f290392e/activemq-core/src/main/java/org/apache/activemq/broker/region/MessageReference.java#L55) и [isEmpty](https://github.com/apache/activemq/blob/24cd2b3f2902242fc8b62bdcaf098405f290392e/activemq-core/src/main/java/org/apache/activemq/broker/region/cursors/PendingMessageCursor.java#L59) занимают восьмое и девятое места. Их исключение возвращает [flushToDisk](https://github.com/apache/activemq/blob/24cd2b3f2902242fc8b62bdcaf098405f290392e/activemq-core/src/main/java/org/apache/activemq/broker/region/cursors/FilePendingMessageCursor.java#L419-L425) с 12 на 10.

В дополнительном расчёте перед распределением трёх мест убраны все предложения, не проходящие тот же фильтр последнего байта. Сами связи и веса сохранены. Подсчёт ниже дан в задачах, стрелка показывает исходную и повторную оценку. Последний столбец сравнивает `flow` с `nearest` после фильтра.

| Выборка | Named | Flow | Nearest | Выигрыши / потери |
|---|---:|---:|---:|---:|
| Hive и Hadoop, 1 296 | 314 | 299 → 299 | 299 → 302 | 11 / 14 |
| HBase и Cassandra, 946 | 286 | 277 → 278 | 281 → 281 | 6 / 9 |
| Fresh, 1 114 | 310 | 309 → 311 | 304 → 306 | 11 / 6 |

На Fresh относительно `named` восстановлены HDDS-3378 и AMQ-3434, остаются 5 выигрышей и 4 потери. У `caller` исключать было нечего. Это проверка чувствительности после просмотра результатов. Факт выполнения вызова и первопричина здесь не установлены. Использованы описания из выгрузки.

## Воспроизведение

Из `deep` с кэшами исходных [рангов методов](../methods.py), маршрутов, исходников и меток.

```bash
export PYTHONPATH=".:${PYTHONPATH:-}"
RCA_SCOPE=fresh python audit/method_pool.py
RCA_SCOPE=original python audit/method_pool.py
RCA_SCOPE=fresh python audit/flow_paths.py
```

[Fresh](fresh_methods.csv) и [остальные задачи](original_methods.csv) содержат ранги и числа исключённых кандидатов. Суффикс `_body` указывает на фильтр деклараций с телом, `_outside_top10` считает исключаемые подсказки в исходной десятке. [Сводка Fresh](fresh_method_totals.csv) и [сводка исходной выборки](original_method_totals.csv) считают задачи. В [статических путях](flow_paths.csv) указаны все принятые предложения исходного `flow` при расхождении с `named`, включая разные точки, ведущие к одному методу. `depth` — число шагов по локальным определениям, `typed` — совпадение простого имени типа. Нулевой ранг означает отсутствие в сохранённой тридцатке.

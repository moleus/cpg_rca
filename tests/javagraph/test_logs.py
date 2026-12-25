"""Log lines are found in the code, and only a line that every run writes proves by its absence that a method did not run."""

from src.javagraph.logs import LogIndex, find_failure, observe, read_records
from src.javagraph.project import Project
from src.javagraph.reading import parse

SOURCE = b"""package app;
class Store {
    private static final Logger LOG = LoggerFactory.getLogger(Store.class);
    void open(String name) {
        LOG.info("Opening the store {}", name);
        read(name);
    }
    void read(String name) {
        if (name.isEmpty()) {
            LOG.warn("The store has no name");
        }
        load(name);
        LOG.info("The store {} is ready", name);
    }
    void load(String name) {
        throw new IllegalStateException("broken block");
    }
    void close() {
        int left = 1;
        LOG.info("Closing the store, blocks left: " + left);
    }
}
"""
LOG = """2026-12-25 10:00:00,001 INFO  [main] app.Store: Opening the store users
2026-12-25 10:00:00,002 ERROR [main] app.Main: Request failed
java.lang.IllegalStateException: broken block
\tat app.Store.load(Store.java:16)
\tat app.Store.read(Store.java:12)
\t... 2 more
"""


def setup():
    project = Project([("app/Store.java", *parse(SOURCE))])
    return project, LogIndex(project), {project.methods[m].name: m for m in range(len(project.methods))}


def test_records():
    records = read_records(LOG.splitlines())
    assert [(r.number, r.level, r.logger) for r in records] == [(1, 2, "Store"), (2, 4, "Main")]
    assert records[1].traces[0].exception == "java.lang.IllegalStateException"
    assert records[1].traces[0].frames == [("app.Store", "load", 16), ("app.Store", "read", 12)]


def test_failure_is_the_last_error_or_the_given_text():
    records = read_records(LOG.splitlines())
    assert find_failure(records).number == 2
    assert find_failure(records, "Opening the store").number == 1
    assert find_failure(records, "no such text") is None


def test_stack_trace_gives_the_starts_and_the_callers():
    _, index, ids = setup()
    found = observe(index, read_records(LOG.splitlines())[1])
    assert [(s.method, s.line) for s in found.starts] == [(ids["load"], 16), (ids["read"], 12)]
    assert found.stack_callers == {ids["load"]: (ids["read"], 12, "load")}


def test_only_a_certain_line_is_absent():
    project, index, ids = setup()
    ran, absent = index.ran_and_absent(read_records(LOG.splitlines()))
    assert ran == {ids["open"]}
    assert absent == {ids["close"]}         # read() may have failed before its line, the warning has a condition


def test_level_that_is_off_proves_nothing():
    _, index, _ = setup()
    assert index.ran_and_absent(read_records(LOG.splitlines()[1:]))[1] == set()

"""Reads a log file and finds the statements of the code that wrote its lines."""

import re
from collections import defaultdict
from typing import NamedTuple

from .walk import Start

LEVELS = {"trace": 0, "finest": 0, "finer": 0, "debug": 1, "fine": 1, "info": 2, "warn": 3, "warning": 3, "error": 4, "exception": 4, "fatal": 5, "severe": 5}
ERROR = 4
LEVEL = re.compile(r"(?<![\w.])(TRACE|DEBUG|INFO|WARN|WARNING|ERROR|FATAL|SEVERE)(?![\w.])")
TIME = re.compile(r"\d{1,2}:\d{2}:\d{2}|\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{2}")
AFTER_LEVEL = re.compile(r"\s*[\[:|-]|\s+[\w.$]+\s*[:\]-]")
FRAME = re.compile(r"\bat\s+(?:[\w.@-]*/)*((?:[\w$]+\.)+)([\w$<>]+)\s*\(([^()]*)\)")
FRAME_LINE = re.compile(r"\.\w+:(\d+)")
MORE_FRAMES = re.compile(r"\s*(\.\.\. \d+ (more|common)|- (locked|waiting))")
EXCEPTION = re.compile(r"\b((?:[a-z_]\w*\.)+[A-Z][\w$]*(?:Exception|Error|Throwable|Failure)|[A-Z]\w+(?:Exception|Error))\b(?::\s*(.*))?")
# Class that wrote the line, and the line of the source when the logger prints it: "o.a.Foo:", "[main:Foo@120]", "Foo.java:120", "Foo:120 -".
CLASS_AT_LINE = re.compile(r"([A-Z][\w$]*)@(\d+)\]")
FULL_CLASS = re.compile(r"\b(?:[a-z]\w*\.)+([A-Z][\w$]*)")
SHORT_CLASS = re.compile(r"\b([A-Z][\w$]*)(?:\.java)?(?=\s*(?:[:@(\]]|- ))")
SOURCE_LINE = re.compile(r"[:@(]\s*(?:line )?(\d+)\)?|(?:\.java)?:\w+\((\d+)\)")

PLACEHOLDER = re.compile(r"\{\w*\}|%[-+0-9.,]*[a-zA-Z]|\{\d+(?:,[^}]*)?\}")
VALUE = "\0"                # stands for a value in a message template
WHOLE_WORD = re.compile(r"(?<![A-Za-z\0])[A-Za-z]{3,}(?![A-Za-z\0])")
MIN_LETTERS, MIN_LETTERS_SAME_CLASS = 10, 4     # literal text that is enough to recognise a statement
MAX_LINES_AWAY = 12
COST_OF_FRAME, MAX_COST_OF_FRAME, COST_OF_LOG_WITH_TRACE = 0.25, 3.0, 0.5


class Trace(NamedTuple):
    exception: str
    message: str
    frames: list            # (class, method, line), the line is 0 when it is not known


class Record(NamedTuple):
    number: int             # line of the file
    level: int
    logger: str             # simple name of the class that wrote it, '' when the line does not name it
    source_line: int        # 0 when the logger does not print it
    text: list              # the message and the lines after it, without stack traces
    traces: list            # an exception and its causes


class Template(NamedTuple):
    """A log statement of the code."""
    method: int
    line: int
    level: int              # -1 when only the running program knows it
    pieces: list            # literal pieces of the message
    letters: int
    is_certain: bool        # as in syntax.LogStatement


# ---------- the file ----------
def read_records(lines):
    """Records of a log file. A line without a level belongs to the record before it."""
    out = []
    for number, line in enumerate(lines, 1):
        line = line.rstrip()
        frames = FRAME.findall(line)
        if frames and out:
            if not out[-1].traces:
                out[-1].traces.append(Trace("", "", []))
            for cls, method, where in frames:
                at = FRAME_LINE.search(where)
                out[-1].traces[-1].frames.append((cls.rstrip("."), method, int(at.group(1)) if at else 0))
            continue
        level = LEVEL.search(line[:160])
        if level and (TIME.search(line[:level.start() + 60]) or AFTER_LEVEL.match(line[level.end():])):
            text = line[level.end():].lstrip("] :|-")
            out.append(Record(number, LEVELS[level.group(1).lower()], *_logger(text, line[:level.start()]), [text], []))
        elif out and line.strip() and not MORE_FRAMES.match(line):
            found = EXCEPTION.search(line)
            if found:
                out[-1].traces.append(Trace(found.group(1), found.group(2) or "", []))
            out[-1].text.append(line)
    return out


def _logger(after, before):
    """(class, line of the source) of a record: the text after the level is looked at first."""
    found = CLASS_AT_LINE.search(after[:200])
    if found:
        return found.group(1).split("$")[0], int(found.group(2))
    places = [(pattern, text) for pattern in (FULL_CLASS, SHORT_CLASS) for text in (after[:160], before)]
    found = next((m for m in (pattern.search(text) for pattern, text in places) if m), None)
    if found is None:
        return "", 0
    at = SOURCE_LINE.match(found.string[found.end():])
    return found.group(1).split("$")[0], int(at.group(1) or at.group(2)) if at else 0


def find_failure(records, text=None):
    """The last record that has the text; without a text the last error, or the last record of the highest level."""
    if text is not None:
        return next((r for r in reversed(records) if any(text in line for line in r.text)), None)
    highest = min(ERROR, max((r.level for r in records), default=0))
    return next((r for r in reversed(records) if r.level >= highest), None)


# ---------- the code ----------
def letters(text):
    return sum(map(str.isalpha, text))


def literal_pieces(message):
    """Pieces of a message template with at least two letters."""
    pieces = [q.strip(" .:,;-'\"()[]=!") for part in message if part for q in PLACEHOLDER.split(part)]
    return [p for p in pieces if letters(p) >= 2]


def rarest_word(message):
    """The longest word of the template that no value can touch, '' when there is none."""
    text = PLACEHOLDER.sub(VALUE, "".join(part or VALUE for part in message))
    return max(WHOLE_WORD.findall(text), key=len, default="")


def has_pieces(pieces, text):
    """Does the text have all pieces in this order?"""
    at = 0
    for piece in pieces:
        at = text.find(piece, at)
        if at < 0:
            return False
        at += len(piece)
    return True


class LogIndex:
    """Log statements of a project, found by a word of the message."""

    def __init__(self, project):
        self.project = project
        self.templates, self._by_word, self._by_class = [], defaultdict(list), defaultdict(list)
        for m, decl in enumerate(project.methods):
            for log in decl.logs:
                pieces = literal_pieces(log.message)
                template = Template(m, log.line, LEVELS.get(log.level, -1), pieces, letters("".join(pieces)), log.is_certain)
                self.templates.append(template)
                self._by_class[self._classes(template)[0]].append(template)
                if pieces:
                    self._by_word[rarest_word(log.message)].append(template)

    def _classes(self, template):
        return self.project.types[self.project.method_type[template.method]].name.split("$")

    def _possible(self, text):
        """Statements that could have written the text."""
        return [t for word in {"", *WHOLE_WORD.findall(text)} for t in self._by_word.get(word, ()) if has_pieces(t.pieces, text)]

    def written_by(self, record):
        """Statements that fit the record best: by the text, or by the class and the line of the source."""
        text, best, out = "\n".join(record.text), 0, []
        for s in self._possible(text):
            is_same_class = record.logger in self._classes(s)
            if s.letters < (MIN_LETTERS_SAME_CLASS if is_same_class else MIN_LETTERS):
                continue
            is_near = is_same_class and record.source_line and abs(record.source_line - s.line) <= 3
            score = s.letters + 30 * is_same_class + 30 * bool(is_near)
            if score >= best:
                out = [s] if score > best else [*out, s]
                best = score
        if not out and record.logger and record.source_line:
            near = [s for s in self._by_class.get(record.logger, ()) if abs(s.line - record.source_line) <= MAX_LINES_AWAY]
            out = sorted(near, key=lambda s: abs(s.line - record.source_line))[:1]
        return out

    def ran_and_absent(self, records):
        """(methods whose log line is there, methods that write a line on every run and whose line is absent).
        A level is on when the log has a line of this level or of a lower one."""
        ran, possible = set(), set()
        for text, record in {"\n".join(r.text): r for r in records}.items():
            possible.update((t.method, t.line) for t in self._possible(text))
            found = {t.method for t in self.written_by(record)}
            if len(found) == 1:
                ran |= found
        lowest = min((r.level for r in records), default=0)
        absent = {t.method for t in self.templates if t.is_certain and t.level >= lowest and t.letters >= MIN_LETTERS and (t.method, t.line) not in possible}
        return ran, absent - ran


class Observation(NamedTuple):
    """What the log says about the failure, in terms of the code."""
    starts: list            # walk.Start
    stack_callers: dict     # method -> (caller, line, name of the called method)
    message: str


def observe(index, record):
    """The failing line in the code: the statement that wrote the record, and the stack traces under it."""
    project, starts, callers = index.project, [], {}
    for trace in record.traces:
        frames = [(m, line) for m, line in ((project.find_frame(cls, method, line), line) for cls, method, line in trace.frames) if m >= 0]
        for depth, (m, line) in enumerate(frames):
            decl = project.methods[m]
            starts.append(Start(m, line if decl.start <= line <= decl.end else 0, min(COST_OF_FRAME * depth, MAX_COST_OF_FRAME), is_whole=depth == 0))
            if depth:
                below = frames[depth - 1][0]
                callers.setdefault(below, (m, line, project.methods[below].name))
    starts += [Start(t.method, t.line, COST_OF_LOG_WITH_TRACE if starts else 0.0, is_log=True) for t in index.written_by(record)]
    return Observation(starts, callers, "\n".join([*record.text, *(t.message for t in record.traces)]))

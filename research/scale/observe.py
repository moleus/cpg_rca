"""Turn a bug description into observations: stack blocks, log lines, exception headers. Prose is kept apart."""

import re

FRAME = re.compile(r"\bat\s+(?:[\w.@-]*/)*((?:[\w$]+\.)+)([\w$<>]+)\s*\(([^()]*)\)")
HEADER = re.compile(r"((?:[a-zA-Z_][\w$]*\.)+[A-Z][\w$]*|[A-Z][\w$]*(?:Exception|Error|Throwable))(?::\s*(.*))?$")
EXC = re.compile(r"\b((?:[a-z_][\w]*\.)+[A-Z][\w$]*(?:Exception|Error|Throwable|Fault|Failure|Timeout\w*|Closed\w*|Expired\w*)|"
                 r"[A-Z]\w+(?:Exception|Error))\b(?::\s*(.{0,300}))?")
LEVEL = re.compile(r"(?<![\w.])(TRACE|DEBUG|INFO|WARN|WARNING|ERROR|FATAL|SEVERE)(?![\w.])")
TIME = re.compile(r"\d{1,2}:\d{2}:\d{2}|\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{2}")
AT = re.compile(r"([A-Z][\w$]*)@(\d+)\]")
QUALIFIED = re.compile(r"\b(?:[a-z][\w]*\.)+([A-Z][\w$]*)")
LOGGER = re.compile(r"\b((?:[a-z][\w]*\.)+)([A-Z][\w$]*)|\b()([A-Z][\w$]*)(?:\.java)?(?=\s*(?:[:@(\]]|- ))")
SITE = re.compile(r"[:@(]\s*(?:line )?(\d+)\)?|(?:\.java)?:\w+\((\d+)\)")
RANK = {"TRACE": 0, "DEBUG": 1, "INFO": 2, "WARN": 3, "WARNING": 3, "ERROR": 4, "FATAL": 5, "SEVERE": 5}
MARKUP = re.compile(r"\{(?:code|noformat|quote|panel)[^}]*\}")


def parse(description):
    """Return {'blocks': [...], 'logs': [...], 'headers': [...], 'prose': str}.

    block = {'exc': type, 'msg': text, 'cause': bool, 'frames': [(class, method, file, line)]}
    log   = {'level': 0-5, 'cls': simple class or '', 'line': int, 'msg': text}
    """
    text = MARKUP.sub("\n", (description or "").replace("\r", ""))
    blocks, logs, headers, prose = [], [], [], []
    last, open_block = None, None
    for raw in text.split("\n"):
        line = raw.strip().lstrip("|>*# ").strip()
        if not line:
            continue
        frames = FRAME.findall(line)
        if frames:
            if open_block is None:
                exc, msg, cause = last or ("", "", False)
                open_block = {"exc": exc, "msg": msg, "cause": cause, "frames": []}
                blocks.append(open_block)
            for cls, method, where in frames:
                m = re.match(r"\s*([\w$]+\.(?:java|scala|kt|groovy))(?:\s*:\s*(\d+))?", where)
                open_block["frames"].append((cls.rstrip("."), method, m.group(1) if m else "", int(m.group(2)) if m and m.group(2) else 0))
            rest = line[:line.find("at ")].strip() if len(frames) > 0 else ""
            if rest:
                h = EXC.search(rest)
                if h and not open_block["exc"]:
                    open_block["exc"], open_block["msg"] = h.group(1), (h.group(2) or "").strip()
                    headers.append((h.group(1), (h.group(2) or "").strip()))
            continue
        if re.match(r"\.\.\. \d+ (more|common)", line) or line.startswith("- locked") or line.startswith("- waiting"):
            continue
        open_block = None
        h = EXC.search(line)
        if h:
            headers.append((h.group(1), (h.group(2) or "").strip()))
            last = (h.group(1), (h.group(2) or "").strip(), "Caused by" in line)
        lv = LEVEL.search(line[:160])
        if lv and (TIME.search(line[:lv.start() + 60]) or re.match(r"\s*[\[:|-]|\s+[\w.$]+\s*[:\]-]", line[lv.end():])):
            rest = line[lv.end():].lstrip("] :|-")
            cls, at = "", 0
            a = AT.search(rest[:200])
            if a:
                cls, at = a.group(1).split("$")[0], int(a.group(2))
            else:
                c = QUALIFIED.search(rest[:160]) or QUALIFIED.search(line[:lv.start()]) or LOGGER.search(rest[:160]) or LOGGER.search(line[:lv.start()])
                if c:
                    cls = [g for g in c.groups() if g and g[0].isupper()][0].split("$")[0]
                    n = SITE.match(c.string[c.end():])
                    at = int(n.group(1) or n.group(2) or 0) if n else 0
            logs.append({"level": RANK[lv.group(1)], "cls": cls, "line": at, "msg": rest[:600]})
        elif not h:
            prose.append(line)
        elif len(line) > len(h.group(0)) + 40:
            prose.append(line)
        if not h:
            last = last if lv is None and len(line) < 200 and blocks == [] and last and line[:1].islower() else None
    return {"blocks": blocks, "logs": logs, "headers": headers, "prose": "\n".join(prose)}

"""Split an issue report (or a symptom description) into runtime-log evidence and prose,
and map evidence onto functions of an index. No ground truth is read here."""
import re

from .astindex import norm

FRAME = re.compile(r'^\s*File "([^"]+)", line (\d+), in (\S+)')
PYTEST_FRAME = re.compile(r'^\s*(\S+\.py):(\d+): in (\S+)')
TB_HEAD = re.compile(r'^\s*Traceback \(most recent call last\)')
EXC_LINE = re.compile(r'^\s*([A-Za-z_][\w\.]*(?:Error|Exception|Warning|Exit|Interrupt|Failure|Timeout))(?::\s*(.*))?$')
LEVEL = re.compile(r'(?:^|[\s\[\(])(ERROR|WARNING|WARN|CRITICAL|FATAL|INFO|DEBUG)(?:[\]\):\s]|$)')
TIMESTAMP = re.compile(r'\d{4}-\d\d-\d\d[ T]\d\d:\d\d')
PREFIXED = re.compile(r'^\s*(?:ERROR|Error|WARNING|Warning|error|warning)\s*:')
QUOTED = re.compile(r'`([^`\n]{12,200})`|"([^"\n]{12,200})"')


class Evidence:
    pass


def extract_issue(text):
    """Return Evidence for an issue report whose logs are embedded in the text."""
    ev = Evidence()
    lines = text.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    log_idx = set()
    blocks = []   # list of lists of frames (path, line, func)
    exc_lines = []
    i, n = 0, len(lines)
    while i < n:
        ln = lines[i]
        if TB_HEAD.match(ln):
            frames, j = [], i + 1
            log_idx.add(i)
            while j < n and (lines[j].startswith((' ', '\t')) or FRAME.match(lines[j])):
                m = FRAME.match(lines[j])
                if m:
                    frames.append((m.group(1), int(m.group(2)), m.group(3)))
                log_idx.add(j)
                j += 1
            if j < n and lines[j].strip():
                log_idx.add(j)
                m = EXC_LINE.match(lines[j])
                if m:
                    exc_lines.append((m.group(1), m.group(2) or '', lines[j].strip()))
                j += 1
            blocks.append(frames)
            i = j
            continue
        m = PYTEST_FRAME.match(ln)
        if m:
            blocks.append([(m.group(1), int(m.group(2)), m.group(3))])
            log_idx.add(i)
        elif FRAME.match(ln):
            m2 = FRAME.match(ln)
            blocks.append([(m2.group(1), int(m2.group(2)), m2.group(3))])
            log_idx.add(i)
        else:
            m = EXC_LINE.match(ln)
            if m and len(ln) < 400:
                exc_lines.append((m.group(1), m.group(2) or '', ln.strip()))
                log_idx.add(i)
            elif (LEVEL.search(ln) or TIMESTAMP.search(ln) or PREFIXED.match(ln)) and len(ln) < 600 and ln.strip():
                log_idx.add(i)
        i += 1
    ev.logs_text = '\n'.join(lines[k] for k in sorted(log_idx))
    ev.prose_text = '\n'.join(lines[k] for k in range(n) if k not in log_idx)
    ev.full_text = text
    ev.frames_blocks = blocks
    # lines usable for template matching: exception lines and log-ish lines (not frame / code lines)
    cand = []
    for k in sorted(log_idx):
        l = lines[k]
        if FRAME.match(l) or PYTEST_FRAME.match(l) or TB_HEAD.match(l):
            continue
        if l.startswith((' ', '\t')) and not (LEVEL.search(l) or TIMESTAMP.search(l)):
            continue  # source line echo inside a traceback
        cand.append(l.strip())
    ev.lines = cand
    ev.exc_lines = exc_lines
    return ev


def extract_desc(text):
    """Symptom description: quoted spans are the log-line stand-ins; no raw logs exist."""
    ev = Evidence()
    spans = [a or b for a, b in QUOTED.findall(text)]
    ev.lines = spans
    ev.exc_lines = []
    ev.frames_blocks = []
    ev.logs_text = '\n'.join(spans)
    ev.full_text = text
    prose = QUOTED.sub(' ', text)
    ev.prose_text = prose
    return ev


def map_frames(idx, blocks):
    """Return (frame_fids innermost first, innermost fid or None, n_frames, n_mapped, frame_files)."""
    n_frames = sum(len(b) for b in blocks)
    mapped_blocks = []
    files_seq = []
    for b in blocks:
        mb = []
        for path, line, fn in b:
            f = match_file(idx, path)
            if f is None:
                continue
            files_seq.append(f)
            fid = match_func(idx, f, fn, line)
            if fid is not None:
                mb.append(fid)
        mapped_blocks.append(mb)
    order, seen = [], set()
    for mb in reversed(mapped_blocks):
        for fid in reversed(mb):
            if fid not in seen:
                seen.add(fid)
                order.append(fid)
    fseen, ffiles = set(), []
    for f in reversed(files_seq):
        if f not in fseen:
            fseen.add(f)
            ffiles.append(f)
    return order, (order[0] if order else None), n_frames, len(order), ffiles


def match_file(idx, path):
    path = path.replace('\\', '/')
    parts = [p for p in path.split('/') if p]
    for i in range(len(parts)):
        key = '/'.join(parts[i:])
        c = idx.fkey.get(key)
        if c:
            return c[0] if len(c) == 1 else (sorted(c, key=len)[0] if i > 0 else c[0])
    return None


def match_func(idx, rel, name, line):
    best, bd = None, None
    for fid in idx.funcs_in_file.get(rel, []):
        r = idx.funcs[fid]
        if r['short'] != name:
            continue
        d = 0 if r['lo'] <= line <= r['hi'] else min(abs(line - r['lo']), abs(line - r['hi']))
        if bd is None or d < bd:
            best, bd = fid, d
    return best


def match_sites(idx, ev):
    """Match evidence lines to message sites. Returns {fid: weight}, per-fid pure-log flag, n matched lines."""
    lines = [norm(l) for l in ev.lines]
    exc_names = {}
    for name, msg, raw in ev.exc_lines:
        exc_names[norm(raw)] = name
    w = {}
    pure_log = set()
    nl = max(len(lines), 1)
    matched_lines = 0
    for j, line in enumerate(lines):
        if not line:
            continue
        hits = []
        for fid, typ, pieces, exc, longest in idx.sites:
            if longest not in line:
                continue
            pos, ok = 0, True
            for p in pieces:
                k = line.find(p, pos)
                if k < 0:
                    ok = False
                    break
                pos = k + len(p)
            if ok:
                bonus = 2.0 if (exc and exc_names.get(line) == exc) else 1.0
                hits.append((fid, typ, bonus))
        if hits:
            matched_lines += 1
            for fid, typ, bonus in hits:
                w[fid] = w.get(fid, 0.0) + bonus / len(hits) * (1.0 + (j + 1) / (nl + 1))
                if typ == 'log':
                    pure_log.add(fid)
    return w, pure_log, matched_lines

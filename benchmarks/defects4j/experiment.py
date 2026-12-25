import zlib


def log_lines(bug, share):
    """Log lines of the failing run when `share` % of the methods write one: (methods whose line is there, methods whose line is absent).
    A hash of the name decides which methods write a line, the real run decides whether the line is there."""
    project = bug.project
    logged = {m for m in bug.candidates if not project.methods[m].is_initializer            # the record of the run has no static blocks
              and zlib.crc32(f"{project.label(m)}/{len(project.methods[m].params)}".encode()) % 100 < share}
    return logged & bug.ran, logged - bug.ran


def kept_methods(bug, pruning, share):
    """Methods that stay when these log lines are known."""
    present, absent = log_lines(bug, share)
    return pruning.may_have_run(bug.roots, absent, present) & bug.candidates

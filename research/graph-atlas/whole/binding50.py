"""Filter operation promotions using pinned WSDL interface declarations."""
from hashlib import sha256

import numpy as np


def bind(rows, base, flag, names):
    if not len(rows) or len(rows) != len(flag) or len(rows) != len(base):
        raise ValueError("incomplete order")
    if np.any((flag != 0) & (flag != 1)):
        raise ValueError("operation flag")
    eligible = []
    active = np.zeros(len(rows), dtype=np.int8)
    for i, row in enumerate(rows):
        if row[0]:
            raise ValueError("expected anonymous candidate")
        if row[1].isdecimal() and row[3] == "1" and row[15] == "0":
            eligible.append(i)
            if flag[i]:
                raw = row[2].rsplit(":", 1)[1].split(" ", 1)[1]
                active[i] = sha256(raw.encode()).hexdigest() in names
        elif flag[i]:
            raise ValueError("ineligible promotion")
    shift = np.zeros_like(active)
    shift[eligible] = np.roll(active[eligible], len(eligible) // 2)
    assert active.sum() == shift.sum()
    flags = {"interface": active, "shift": shift}
    order = -base.astype(np.int64)
    return flags, {k: order + (len(rows) + 1) * v.astype(np.int64) for k, v in flags.items()}

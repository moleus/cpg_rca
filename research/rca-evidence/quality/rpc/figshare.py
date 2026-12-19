"""Read the pinned Figshare tar.gz in bounded HTTP chunks, caching only private log CSV."""

from concurrent.futures import ThreadPoolExecutor
from collections import deque
import subprocess, hashlib, gzip, io, os, re, tarfile, shutil, time
from pathlib import Path

URL = "https://ndownloader.figshare.com/files/71725531"
SIZE = 4462049390
MD5 = "53bcd2afeec448b9bc7d8ffe9c3f9fd4"
TMP = Path(os.environ.get("RCA_QUALITY", "/tmp/quality")) / "fig"
SHA256 = "ab41dbc65701395363246be92c4a9355bb27460a6895f6834d907812fd295404"
CHUNK = 32 * 1024**2


def part(i):
    j = min(i + CHUNK, SIZE)
    for n in range(6):
        result = subprocess.run(
            [
                "curl",
                "-fsSL",
                "--max-filesize",
                str(CHUNK),
                "--max-time",
                "150",
                "--range",
                f"{i}-{j - 1}",
                URL,
            ],
            stdout=subprocess.PIPE,
        )
        if not result.returncode and len(result.stdout) == j - i:
            return result.stdout
        time.sleep(2**n)
    raise RuntimeError(i)


class Stream:
    def __init__(self, pool):
        self.md5 = hashlib.md5(usedforsecurity=False)
        self.sha = hashlib.sha256()
        self.pending = deque()
        self.pool = pool
        self.buf = io.BytesIO()
        self.pos = 0
        self.sent = 0
        self.fill()

    def fill(self):
        while self.sent < SIZE and len(self.pending) < 4:
            self.pending.append(self.pool.submit(part, self.sent))
            self.sent += CHUNK

    def read(self, n):
        data = self.buf.read(n)
        if len(data) < n and self.pending:
            block = self.pending.popleft().result()
            self.fill()
            self.md5.update(block)
            self.sha.update(block)
            self.pos += len(block)
            if (self.pos // CHUNK) % 8 == 1:
                print(self.pos, SIZE, flush=True)
            self.buf = io.BytesIO(block)
            data += self.buf.read(n - len(data))
        return data


def extract():
    TMP.mkdir(exist_ok=True, parents=True)
    found = {}
    with ThreadPoolExecutor(4) as pool:
        stream = Stream(pool)
        with gzip.GzipFile(fileobj=stream) as raw:
            with tarfile.open(fileobj=raw, mode="r|", bufsize=2**20) as tar:
                for m in tar:
                    key = re.fullmatch(
                        r"data/(re[23](?:ob|tt|ss)_[a-zA-Z0-9_-]+)/logs.csv", m.name
                    )
                    if not key or not m.isfile():
                        continue
                    k = key[1]
                    assert k not in found
                    out = TMP / (k + ".csv.gz")
                    tmp = out.with_suffix(".partial")
                    with gzip.open(tmp, "wb", compresslevel=1) as f:
                        shutil.copyfileobj(tar.extractfile(m), f, 2**20)
                    tmp.rename(out)
                    found[k] = m.size
            while raw.read(2**20):
                pass
        assert stream.pos == SIZE and stream.md5.hexdigest() == MD5
        assert stream.sha.hexdigest() == SHA256
        print(
            "verified",
            len(found),
            sum(found.values()),
            stream.sha.hexdigest(),
            flush=True,
        )
        (TMP / "verified").write_text(stream.sha.hexdigest() + "\n")


if __name__ == "__main__":
    extract()

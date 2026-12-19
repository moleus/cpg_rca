from pathlib import Path
import subprocess, re, hashlib
from .data import root
from .report import by_key, save


def run():
    pairs = by_key("fourth-pairs")
    data = []
    for revision in ["parent", "fix", "transient_only", "restore_cache"]:
        dest = root / "serialization-probe" / revision
        dest.mkdir(exist_ok=True, parents=True)

        def get(key, path):
            version = "parent" if revision in ("parent", "transient_only") else "fix"
            return subprocess.check_output(
                [
                    "git",
                    "-C",
                    root / "wicket.git",
                    "show",
                    pairs[key][version] + ":" + path,
                ],
                text=True,
            )

        base = "wicket/src/main/java/org/apache/wicket/markup/html/"
        font = get(
            "WICKET-819",
            "jdk-1.4/" + base + "image/resource/DefaultButtonImageResource.java",
        )
        raw = get("WICKET-1701", base + "CompressedPackageResource.java")
        stream = re.findall(
            r"^\tprotected abstract class CompressingResourceStream .*?^\t}",
            raw,
            re.M | re.S,
        )
        assert len(stream) == 1
        stream = stream[0]
        if revision == "transient_only":
            assert stream.count("private SoftReference") == 1
            stream = stream.replace(
                "private SoftReference", "private transient SoftReference"
            )
        elif revision == "restore_cache":
            assert stream.count("private transient SoftReference") == 1
            stream = stream.replace(
                "private transient SoftReference", "private SoftReference"
            )
        target = dest / "SerializationProbe.java"
        target.write_text(
            Path("runtime/SerializationProbe.java.in")
            .read_text()
            .replace("@STREAM@", stream)
        )
        button = dest / "DefaultButtonImageResource.java"
        button.write_text(font)
        subprocess.run(["javac", "-proc:none", "-d", dest, button, target], check=True)
        for rep in range(3):
            stdout = subprocess.check_output(
                [
                    "java",
                    "-Djava.awt.headless=true",
                    "-cp",
                    dest,
                    "org.apache.wicket.markup.html.image.resource.SerializationProbe",
                ],
                text=True,
            )
            assert len(stdout.splitlines()) == 4
            for line in stdout.splitlines():
                test, observed, outcome = line.split()
                cache = test.startswith("stream")
                if not cache and revision not in ("parent", "fix"):
                    continue
                if cache:
                    expected = {
                        "parent": "java.lang.ref.SoftReference",
                        "fix": "round_trip",
                        "transient_only": "null_cache",
                        "restore_cache": "java.lang.ref.SoftReference",
                    }[revision]
                else:
                    expected = (
                        "sun.font.AttributeMap"
                        if revision == "parent"
                        else "round_trip"
                    )
                assert outcome == expected, (test, revision, observed, outcome)
                data.append(
                    dict(
                        issue="WICKET-1701" if cache else "WICKET-819",
                        revision=revision,
                        jvm=rep,
                        test=test,
                        observed=observed,
                        outcome=outcome,
                        sha256=hashlib.sha256(
                            (stream if cache else font).encode()
                        ).hexdigest(),
                    )
                )
    save("serialization", data)


if __name__ == "__main__":
    run()

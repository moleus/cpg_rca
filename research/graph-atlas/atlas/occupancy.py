import subprocess
from .data import root
from .report import by_key, save


def run():
    pair = by_key("next-pairs")["KARAF-3906"]
    records = []
    for rev in ["parent", "fix"]:
        dest = root / "occupancy-probe" / rev
        dest.mkdir(exist_ok=True, parents=True)
        path = "log/src/main/java/org/apache/karaf/log/core/internal/LruList.java"
        target = dest / "LruList.java"
        target.write_bytes(
            subprocess.check_output(
                ["git", "-C", root / "karaf.git", "show", pair[rev] + ":" + path]
            )
        )
        files = [target, "runtime/OccupancyProbe.java"]
        for name, method in [
            ("PaxLoggingEvent", "default void getProperties() {}"),
            ("PaxAppender", "void doAppend(PaxLoggingEvent e);"),
        ]:
            p = dest / (name + ".java")
            p.write_text(
                "package org.ops4j.pax.logging.spi; public interface "
                + name
                + " { "
                + method
                + " }"
            )
            files.append(p)
        subprocess.run(["javac", "-proc:none", "-d", dest, *files], check=True)
        samples = [
            subprocess.check_output(
                ["java", "-Xmx48m", "-cp", dest, "OccupancyProbe"],
                text=True,
                timeout=10,
            )
            for _ in range(3)
        ]
        assert len(set(samples)) == 1
        for line in samples[0].splitlines():
            cap, count, bad, clear_full, other, flag, word = line.split(",")
            assert int(count) == sum(4**i for i in range(6))
            assert other == flag == "0" and bad == clear_full
            assert bool(int(bad)) == (rev == "parent" and int(cap) < 5)
            assert word == ("A" * int(cap) + "C" if int(bad) else "")
            records.append(
                dict(
                    revision=rev,
                    capacity=cap,
                    paths=count,
                    null_paths=bad,
                    first_clear_full=clear_full,
                    other_instance=other,
                    changed_flag_on_first_null=flag,
                    shortest=word,
                )
            )
    save("occupancy", records)


if __name__ == "__main__":
    run()

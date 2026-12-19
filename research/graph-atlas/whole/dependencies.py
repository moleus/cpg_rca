"""Small fixed external signature set. Download public artifacts, never run them."""

import csv
import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from source import fetch, work

coords = """org.apache.hadoop:hadoop-common:2.6.0
org.apache.hadoop:hadoop-mapreduce-client-core:2.6.0
org.apache.hadoop:hadoop-mapreduce-client-common:2.6.0
org.apache.hadoop:hadoop-hdfs:2.6.0
org.apache.hadoop:hadoop-yarn-api:2.6.0
org.apache.hbase:hbase-client:1.2.4
org.apache.hbase:hbase-common:1.2.4
org.apache.hbase:hbase-server:1.2.4
org.apache.avro:avro:1.8.1
org.apache.avro:avro-mapred:1.8.1:hadoop2
org.apache.accumulo:accumulo-core:1.6.2
commons-cli:commons-cli:1.2
commons-lang:commons-lang:2.4
commons-logging:commons-logging:1.2
commons-io:commons-io:2.4
commons-collections:commons-collections:3.2.2
commons-codec:commons-codec:1.9
commons-net:commons-net:3.1
log4j:log4j:1.2.16
hsqldb:hsqldb:1.8.0.10
junit:junit:4.12
org.hamcrest:hamcrest-core:1.3
org.mockito:mockito-all:1.9.5
org.slf4j:slf4j-api:1.7.7
com.google.guava:guava:11.0.2
com.google.protobuf:protobuf-java:2.5.0
org.codehaus.jackson:jackson-core-asl:1.9.13
org.codehaus.jackson:jackson-mapper-asl:1.9.13""".splitlines()


def resolve(coord):
    group, artifact, version, *extra = coord.split(":")
    name = "-".join([artifact, version, *extra]) + ".jar"
    dest = work / "lib" / name
    url = (
        "https://repo.maven.apache.org/maven2/"
        + group.replace(".", "/")
        + "/"
        + artifact
        + "/"
        + version
        + "/"
        + name
    )
    if not dest.exists():
        raw = fetch(url)
        assert (
            hashlib.sha1(raw).hexdigest()
            == fetch(url + ".sha1").decode().strip().split()[0].lower()
        )
        dest.write_bytes(raw)
    return {
        "coord": coord,
        "filename": name,
        "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
    }


def run():
    (work / "lib").mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(resolve, coords))
    lock = Path("classpath.csv")
    if lock.exists():
        with lock.open() as f:
            assert list(csv.DictReader(f)) == rows
    else:
        with lock.open("w") as f:
            w = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    print(len(rows), "artifacts verified")


if __name__ == "__main__":
    run()

import subprocess
from .data import root
from .report import by_key, save

network = "org.apache.flink.runtime.io.network."
channel = "org.apache.flink.shaded.netty4.io.netty.channel.Channel"
stubs = {
    network
    + "ConnectionID": "class ConnectionID { public Object getAddress(){return this;} }",
    network + "NetworkClientHandler": "interface NetworkClientHandler {}",
    network + "PartitionRequestClient": "interface PartitionRequestClient {}",
    network + "partition.consumer.RemoteInputChannel": "class RemoteInputChannel {}",
    network
    + "netty.exception.RemoteTransportException": "class RemoteTransportException extends java.io.IOException { public RemoteTransportException(String s,Object a,Throwable t){ super(s,t); } }",
    channel: "class Channel { public Channel pipeline(){return this;} public <T> T get(Class<T> t){return null;} }",
    "org.slf4j.Logger": "class Logger { public void warn(Object... args){} public void error(Object... args){} }",
    "org.slf4j.LoggerFactory": "class LoggerFactory { public static Logger getLogger(Class<?> t){return new Logger();} }",
    "org.apache.flink.util.ExceptionUtils": "class ExceptionUtils { public static Throwable stripExecutionException(Throwable e){return e.getCause();} public static void rethrowIOException(Throwable e) throws java.io.IOException{throw new java.io.IOException(e);} }",
}


def run():
    output = []
    pair = by_key("flink")["FLINK-20615"]
    for rev in ["parent", "fix"]:
        dest = root / "retry-probe" / rev
        dest.mkdir(exist_ok=True, parents=True)
        target = dest / "PartitionRequestClientFactory.java"
        path = (
            "flink-runtime/src/main/java/org/apache/flink/runtime/io/network/netty/"
            + target.name
        )
        target.write_bytes(
            subprocess.check_output(
                ["git", "-C", root / "flink.git", "show", pair[rev] + ":" + path]
            )
        )
        files = [target, "runtime/RetryProbe.java"]
        for name, body in stubs.items():
            package, cls = name.rsplit(".", 1)
            f = dest / (cls + ".java")
            f.write_text("package " + package + "; public " + body)
            files.append(f)
        subprocess.run(["javac", "-proc:none", "-d", dest, *files], check=True)
        cmd = ["java", "-Xmx64m", "-cp", dest, network + "netty.RetryProbe"]
        samples = [
            subprocess.check_output(cmd, text=True, timeout=10) for _ in range(3)
        ]
        assert len(set(samples)) == 1
        for line in samples[0].splitlines():
            case, key, result, attempts, entries = line.split(",")
            output.append(
                dict(
                    revision=rev,
                    case=case,
                    step=len(output) % 4 + 1,
                    key=key,
                    result=result,
                    attempts=int(attempts),
                    entries=int(entries),
                )
            )
        for case, expected in {
            "healthy": "OOOO 1122 1122",
            "retry_budget": "OOOO 2233 1122",
            "persistent": "EEEE 1122 1122" if rev == "parent" else "EEEE 1234 0000",
            "transient": "EEOE 1122 1122" if rev == "parent" else "EOOO 1233 0122",
        }.items():
            rows = [r for r in output if r["case"] == case and r["revision"] == rev]
            state = " ".join(
                "".join(str(r[k])[0].upper() for r in rows)
                for k in ["result", "attempts", "entries"]
            )
            assert state == expected, (case, rev, state)
    save("retry", output)


if __name__ == "__main__":
    run()

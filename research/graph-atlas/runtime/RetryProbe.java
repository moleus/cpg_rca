package org.apache.flink.runtime.io.network.netty;

import java.io.IOException;
import org.apache.flink.runtime.io.network.ConnectionID;
import org.apache.flink.runtime.io.network.PartitionRequestClient;
import org.apache.flink.shaded.netty4.io.netty.channel.Channel;

class NettyClient {
    int attempts;
    int failures;

    NettyClient(int failures) {
        this.failures = failures;
    }

    NettyClient connect(Object address) throws IOException {
        attempts++;
        if (attempts <= failures) throw new IOException("fixture");
        return this;
    }

    NettyClient await() throws InterruptedException {
        return this;
    }

    Channel channel() {
        return new Channel();
    }
}

class NettyPartitionRequestClient implements PartitionRequestClient {
    NettyPartitionRequestClient(Object... args) {}
    boolean incrementReferenceCounter() { return true; }
    boolean disposeIfNotUsed() { return false; }
}

public class RetryProbe {
    static void run(String name, int failures, int retries) throws InterruptedException {
        var transport = new NettyClient(failures);
        var factory = new PartitionRequestClientFactory(transport, retries);
        var a = new ConnectionID();
        var b = new ConnectionID();
        for (var key : new ConnectionID[]{a, a, b, a}) {
            String result;
            try {
                var client = factory.createPartitionRequestClient(key);
                result = client == null ? "null" : "ok";
            } catch (IOException e) {
                result = "error";
            }
            System.out.printf("%s,%s,%s,%d,%d%n", name, key == a ? "A" : "B", result,
                transport.attempts, factory.getNumberOfActiveClients());
        }
    }

    public static void main(String[] args) throws InterruptedException {
        run("transient", 1, 0);
        run("healthy", 0, 0);
        run("retry_budget", 1, 1);
        run("persistent", 20, 0);
    }
}

import java.util.concurrent.CompletableFuture;

public class Main {
    static final Logger LOG = new Logger();
    static int acks;

    public static void main(String[] args) {
        CompletableFuture<Integer> source = new CompletableFuture<>();
        CompletableFuture<String> result = source
                .thenApply(Main::scale)
                .thenApply(v -> "bytes=" + v);
        source.thenAccept(v -> ack());
        receive(source);
        LOG.info(result.join()); // LOG
    }

    static void receive(CompletableFuture<Integer> promise) {
        promise.complete(64); // CAUSE: 64 -> 65
    }

    static int scale(int value) {
        return value * 1024; // CAUSE: 1024 -> 1000
    }

    static void ack() { // NOT
        acks++; // EDIT: acks++ -> acks--
    }
}

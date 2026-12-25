import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public class Main {
    static final BlockingQueue<String> QUEUE = new LinkedBlockingQueue<>();
    static int heartbeats;

    public static void main(String[] args) throws InterruptedException {
        Thread consumer = new Thread(Main::consume);
        consumer.start();
        produce();
        heartbeat();
        consumer.join();
    }

    static void produce() {
        QUEUE.add("txn-9"); // CAUSE: "txn-9" -> "txn-10"
    }

    static void consume() {
        try {
            String event = QUEUE.take();
            System.out.println("applied " + event); // LOG
        } catch (InterruptedException e) {
            throw new IllegalStateException(e);
        }
    }

    static void heartbeat() { // NOT
        heartbeats++; // EDIT: heartbeats++ -> heartbeats += 2
    }
}

import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public class Main {
    static final AtomicInteger PENDING = new AtomicInteger();
    static final AtomicInteger SENT = new AtomicInteger();
    static final AtomicReference<String> ACTIVE = new AtomicReference<>("nn1");

    public static void main(String[] args) {
        enqueue();
        failover();
        count();
        System.out.println(ACTIVE.get() + " pending=" + PENDING.get()); // LOG
    }

    static void enqueue() {
        PENDING.addAndGet(5); // CAUSE: (5) -> (6)
    }

    static void failover() {
        ACTIVE.compareAndSet("nn1", "nn2"); // CAUSE: "nn2" -> "nn3"
    }

    static void count() { // NOT
        SENT.incrementAndGet(); // EDIT: incrementAndGet() -> addAndGet(9)
    }
}

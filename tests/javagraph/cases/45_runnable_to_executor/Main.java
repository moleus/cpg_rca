import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class Main {
    static final Logger LOG = new Logger();
    static volatile int flushed;
    static volatile int noted;

    public static void main(String[] args) throws InterruptedException {
        ExecutorService pool = Executors.newSingleThreadExecutor();
        pool.submit(new FlushTask(12));
        pool.execute(Main::note);
        pool.shutdown();
        pool.awaitTermination(3, TimeUnit.SECONDS);
        LOG.info("flushed=" + flushed); // LOG
    }

    static void note() { // NOT
        noted = 1; // EDIT: = 1 -> = 2
    }
}

class FlushTask implements Runnable {
    private final int entries;

    FlushTask(int entries) {
        this.entries = entries;
    }

    @Override
    public void run() {
        Main.flushed = entries * 2; // CAUSE: * 2 -> * 3
    }
}

public class Main {
    static volatile boolean running = true;
    static volatile int limit;
    static int probes;

    public static void main(String[] args) throws InterruptedException {
        Thread worker = new Thread(Main::work);
        configure();
        worker.start();
        probe();
        stop();
        worker.join();
    }

    static void configure() {
        limit = 4; // CAUSE: = 4 -> = 5
    }

    static void stop() {
        running = false;
    }

    static void work() {
        while (running) {
            Thread.onSpinWait();
        }
        int sum = 0;
        for (int i = 0; i < limit; i++) {
            sum += i;
        }
        System.out.println("worker stopped, sum " + sum); // LOG
    }

    static void probe() { // NOT
        probes++; // EDIT: probes++ -> probes--
    }
}

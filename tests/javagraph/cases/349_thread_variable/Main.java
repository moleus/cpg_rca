public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) throws Exception {
        Thread t = new Worker();
        if (enabled()) {
            t.start();
            t.join();
        }
        ping();
    }

    static boolean enabled() {
        return true; // CAUSE: true -> false
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Worker extends Thread {
    @Override
    public void run() {
        Main.LOG.info("run"); // LOG
    }
}

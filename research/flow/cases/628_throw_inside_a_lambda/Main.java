public class Main {
    static int runs;

    public static void main(String[] args) {
        try {
            run(() -> {
                if (closed()) {
                    throw new IllegalStateException("closed");
                }
            });
            report();
        } catch (IllegalStateException e) {
            runs++;
        }
        idle();
    }

    static boolean closed() {
        return false; // CAUSE: false -> true
    }

    static void run(Runnable code) {
        code.run();
    }

    static void report() {
        System.out.println("ready"); // LOG
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

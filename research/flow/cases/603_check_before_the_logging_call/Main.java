public class Main {
    static int runs;

    public static void main(String[] args) {
        try {
            check();
            report();
        } catch (IllegalStateException e) {
            runs++;
        }
        idle();
    }

    static void check() {
        if (false) { // CAUSE: false -> true
            throw new IllegalStateException("closed");
        }
    }

    static void report() {
        System.out.println("ready"); // LOG
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

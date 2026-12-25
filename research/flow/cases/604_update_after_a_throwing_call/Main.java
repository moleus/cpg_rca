public class Main {
    public static void main(String[] args) {
        int done = 0;
        try {
            check();
            done++;
        } catch (IllegalStateException e) {
        }
        print(done);
        idle();
    }

    static void print(int done) {
        System.out.println("done " + done); // LOG
    }

    static void check() {
        if (false) { // CAUSE: false -> true
            throw new IllegalStateException("closed");
        }
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

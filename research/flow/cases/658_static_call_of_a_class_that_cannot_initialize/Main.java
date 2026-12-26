public class Main {
    public static void main(String[] args) {
        try {
            Config.check();
            System.out.println("checked"); // LOG
        } catch (ExceptionInInitializerError e) {
        }
        idle();
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Config {
    static final int LIMIT = limit();

    static int limit() {
        if (broken()) {
            throw new IllegalStateException();
        }
        return 1;
    }

    static boolean broken() {
        return false; // CAUSE: false -> true
    }

    static void check() {
    }
}

import java.util.List;

public class Main {
    static int size = 1;

    public static void main(String[] args) {
        String result = "done";
        try {
            run();
        } catch (IllegalStateException e) {
            result = "failed";
        }
        System.out.println(result); // LOG
        idle();
    }

    static void run() {
        List.of("a").forEach(x -> check());
    }

    static void check() {
        if (size > 1) { // CAUSE: size > 1 -> size > 0
            throw new IllegalStateException();
        }
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

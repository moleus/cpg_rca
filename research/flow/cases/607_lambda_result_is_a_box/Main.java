import java.util.concurrent.CompletableFuture;

public class Main {
    public static void main(String[] args) {
        System.out.println(show(CompletableFuture.supplyAsync(() -> 2.0, Runnable::run).join())); // LOG
        idle();
    }

    static String show(double value) {
        return "double";
    }

    static String show(Object value) {
        return "object"; // CAUSE: "object" -> "other"
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

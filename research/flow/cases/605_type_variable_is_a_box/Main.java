public class Main {
    public static void main(String[] args) {
        System.out.println(show(same(5L))); // LOG
        idle();
    }

    static <T> T same(T value) {
        return value;
    }

    static String show(long value) {
        return "long";
    }

    static String show(Object value) {
        return "object"; // CAUSE: "object" -> "other"
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

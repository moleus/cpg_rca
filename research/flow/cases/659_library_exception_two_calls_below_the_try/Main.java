public class Main {
    static String text = "7";

    public static void main(String[] args) {
        load();
        String result = "read";
        try {
            outer();
        } catch (NumberFormatException e) {
            result = "bad";
        }
        System.out.println(result); // LOG
        idle();
    }

    static void load() {
        text = "7"; // CAUSE: "7" -> "x"
    }

    static void outer() {
        inner();
    }

    static void inner() {
        Integer.parseInt(text);
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

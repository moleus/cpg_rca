public class Main {
    static Long kept = 4L;

    public static void main(String[] args) {
        System.out.println(show(kept << 1)); // LOG
        idle();
    }

    static String show(long value) {
        return "long"; // CAUSE: "long" -> "number"
    }

    static String show(Object value) {
        return "object";
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

public class Main {
    static Integer kept = 4;

    public static void main(String[] args) {
        System.out.println(show(args.length == 0 ? kept : 0)); // LOG
        idle();
    }

    static String show(int value) {
        return "int"; // CAUSE: "int" -> "number"
    }

    static String show(Object value) {
        return "object";
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

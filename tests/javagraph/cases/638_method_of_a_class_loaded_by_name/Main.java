public class Main {
    public static void main(String[] args) throws ReflectiveOperationException {
        Object value = Class.forName("Main").getMethod("size").invoke(null);
        idle();
        System.out.println(value); // LOG
    }

    public static int size() {
        return 5; // CAUSE: 5 -> 6
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

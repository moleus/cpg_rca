public class Main {
    public static void main(String[] args) {
        Object value = new Size(5);
        idle();
        show(value instanceof Size(int wide) ? wide : 0);
    }

    static void show(int wide) {
        System.out.println(wide); // LOG
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

record Size(int wide) {
    Size {
        wide = wide + 1; // CAUSE: + 1 -> + 2
    }
}

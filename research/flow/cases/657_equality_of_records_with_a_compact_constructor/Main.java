public class Main {
    public static void main(String[] args) {
        System.out.println(new Size(2).equals(new Size(3))); // LOG
        idle();
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

record Size(int value) {
    Size {
        value = value / 1; // CAUSE: / 1 -> / 4
    }
}

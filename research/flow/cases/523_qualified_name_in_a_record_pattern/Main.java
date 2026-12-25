public class Main {
    public static void main(String[] args) {
        Shape shape = new Shape.Dot(3);
        if (shape instanceof Shape.Dot(int size) && allowed()) {
            System.out.println("dot"); // LOG
        }
        idle();
    }

    static boolean allowed() {
        return true; // CAUSE: true -> false
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

interface Shape {
    record Dot(int size) implements Shape {
    }
}

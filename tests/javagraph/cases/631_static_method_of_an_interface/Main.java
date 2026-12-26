public class Main {
    public static void main(String[] args) {
        System.out.println(new Inner().text()); // LOG
        idle();
    }

    static String name() {
        return "outer"; // CAUSE: "outer" -> "main"
    }

    static class Inner implements Named {
        String text() {
            return name();
        }
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

interface Named {
    static String name() {
        return "interface";
    }
}

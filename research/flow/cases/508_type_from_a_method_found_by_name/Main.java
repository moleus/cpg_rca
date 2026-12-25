import java.util.Optional;

public class Main {
    public static void main(String[] args) {
        System.out.println(show(Optional.of(7).get())); // LOG
        idle();
    }

    static String show(int value) {
        return "int"; // CAUSE: "int" -> "number"
    }

    static String show(String value) {
        return "text";
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Box {
    String text = "";

    String get() {
        return text;
    }
}

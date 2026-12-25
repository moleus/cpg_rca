import java.util.ArrayList;
import java.util.List;

public class Main {
    static final List<String> NAMES = new ArrayList<>();

    public static void main(String[] args) {
        fill();
        String result = "found";
        try {
            first();
        } catch (IndexOutOfBoundsException e) {
            result = "none";
        }
        System.out.println(result); // LOG
        idle();
    }

    static void fill() {
        if (true) { // CAUSE: true -> false
            NAMES.add("a");
        }
    }

    static void first() {
        NAMES.get(0);
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

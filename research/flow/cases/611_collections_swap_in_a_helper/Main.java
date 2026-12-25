import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class Main {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>(List.of("a", "b"));
        exchange(names);
        System.out.println(names.get(0)); // LOG
        idle();
    }

    static void exchange(List<String> list) {
        Collections.swap(list, 0, 1); // CAUSE: 0, 1 -> 1, 1
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

import java.util.ArrayList;
import java.util.List;

public class Main {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>();
        System.out.println(Item.show(names.stream().map(name -> true).reduce(true, (a, b) -> a))); // LOG
        idle();
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item implements Comparable<Item> {
    public int compareTo(Item other) {
        return 0;
    }

    static String show(boolean value) {
        return "yes"; // CAUSE: "yes" -> "no"
    }
}

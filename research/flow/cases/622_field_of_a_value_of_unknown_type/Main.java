import java.util.List;
import java.util.TreeSet;

public class Main {
    public static void main(String[] args) {
        System.out.println(new TreeSet<>(List.of(new Item(), new Item())).first().size); // LOG
        idle();
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item implements Comparable<Item> {
    int size;

    Item() {
        size = 3; // CAUSE: 3 -> 4
    }

    public int compareTo(Item other) {
        return 0;
    }
}

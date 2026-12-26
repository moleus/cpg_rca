import java.util.function.Supplier;

public class Main {
    public static void main(String[] args) {
        System.out.println(make().get()); // LOG
        idle();
    }

    static Supplier<String> make() {
        return () -> {
            Item item = new Item();
            return item.name;
        };
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item {
    String name;

    Item() {
        name = "a"; // CAUSE: "a" -> "b"
    }
}

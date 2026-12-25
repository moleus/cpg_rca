public class Main {
    public static void main(String[] args) {
        System.out.println(name(new Item())); // LOG
        idle();
    }

    static String name(Object item) {
        return item instanceof Item found ? found.name : "none";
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

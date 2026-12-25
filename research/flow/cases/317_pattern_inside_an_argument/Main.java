public class Main {
    public static void main(String[] args) {
        Object item = new Item();
        System.out.println(item instanceof Item found ? found.name : "none"); // LOG
        idle();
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

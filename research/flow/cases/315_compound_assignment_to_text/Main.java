public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Item item = new Item();
        String text = "item ";
        text += item;
        LOG.info(text); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item {
    public String toString() {
        return "a"; // CAUSE: "a" -> "b"
    }
}

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Item item = new Item();
        String text = "";
        for (int i = 0; i < 2; i++, text = text + item) {
            ping();
        }
        LOG.info(text); // LOG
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

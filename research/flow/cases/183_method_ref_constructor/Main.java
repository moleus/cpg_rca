import java.util.function.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Function<String, Item> factory = Item::new;
        factory.apply(source());
        ping();
    }

    static String source() {
        return "ann"; // CAUSE: "ann" -> "bob"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item {
    Item(String name) {
        Main.LOG.info(name); // LOG
    }
}

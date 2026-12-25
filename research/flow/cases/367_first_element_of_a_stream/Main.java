import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<Item> items = List.of(new Item());
        LOG.info(items.stream().findFirst().get().label()); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item {
    String label() {
        return "a"; // CAUSE: "a" -> "b"
    }
}

class Tag1 { String label() { return "1"; } }
class Tag2 { String label() { return "2"; } }
class Tag3 { String label() { return "3"; } }
class Tag4 { String label() { return "4"; } }
class Tag5 { String label() { return "5"; } }
class Tag6 { String label() { return "6"; } }

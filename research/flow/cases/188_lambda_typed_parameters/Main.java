import java.util.function.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        BiFunction<Item, Integer, String> show = (Item item, Integer n) -> item.label() + n;
        LOG.info(show.apply(new Item(), count())); // LOG
        other(new Tag());
        ping();
    }

    static int count() {
        return 2; // CAUSE: return 2 -> return 3
    }

    static void other(Tag tag) {
        tag.label();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item {
    String label() {
        return "item"; // CAUSE: "item" -> "unit"
    }
}

class Tag {
    String label() { // NOT
        return "tag"; // EDIT: "tag" -> "t"
    }
}

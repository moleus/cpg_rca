public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String text = cast(Item.class, make()).label();
        other(new Tag());
        LOG.info(text); // LOG
        ping();
    }

    static <T> T cast(Class<T> type, Object o) {
        return type.cast(o);
    }

    static Object make() {
        return new Item();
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

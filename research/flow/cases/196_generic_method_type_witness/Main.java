import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String text = Main.<Item>first(items()).label();
        other(new Tag());
        LOG.info(text); // LOG
        ping();
    }

    static <T> T first(List<?> items) {
        @SuppressWarnings("unchecked")
        T out = (T) items.get(0);
        return out;
    }

    static List<Object> items() {
        return List.of(new Item());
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

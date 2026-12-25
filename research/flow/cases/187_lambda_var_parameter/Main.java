import java.util.*;
import java.util.stream.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<Item> items = List.of(new Item());
        String all = items.stream().map((var x) -> x.label()).collect(Collectors.joining());
        other(new Tag());
        LOG.info(all); // LOG
        ping();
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

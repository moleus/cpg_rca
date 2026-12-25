import java.util.*;
import java.lang.annotation.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<@Checked Item> items = List.of(new Item());
        other(new Tag());
        LOG.info(items.get(0).label()); // LOG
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

@Target(ElementType.TYPE_USE)
@interface Checked {
}

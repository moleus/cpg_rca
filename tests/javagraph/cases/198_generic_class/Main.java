public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Box<Item> box = new Box<>(new Item());
        other(new Tag());
        LOG.info(box.get().label()); // LOG
        ping();
    }

    static void other(Tag tag) {
        tag.label();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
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

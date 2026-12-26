public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        show(new Square());
        other(new Tag());
        ping();
    }

    static <T extends Base & Named> void show(T value) {
        LOG.info(value.label()); // LOG
    }

    static void other(Tag tag) {
        tag.label();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Base {
}

interface Named {
    String label();
}

class Square extends Base implements Named {
    public String label() {
        return "square"; // CAUSE: "square" -> "box"
    }
}

class Tag {
    String label() { // NOT
        return "tag"; // EDIT: "tag" -> "t"
    }
}

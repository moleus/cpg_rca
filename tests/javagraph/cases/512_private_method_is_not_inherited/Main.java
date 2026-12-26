import java.util.List;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(new TreeReader().run(List.of("a").iterator())); // LOG
    }
}

class Reader {
    private String push(int n) { // NOT
        return "n " + n; // EDIT: "n " -> "m "
    }
}

class TreeReader extends Reader {
    String run(java.util.Iterator<?> it) {
        return push(it.next());
    }

    String push(Object o) {
        return "got " + o; // CAUSE: "got " -> "took "
    }
}

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        new Source().spare(1);
        LOG.info("merged " + merge('a', 'b')); // LOG
    }

    static int merge(final /* the parts */ char... items) {
        return items.length; // CAUSE: items.length -> items.length + 1
    }
}

class Source {
    int spare(int x) { // NOT
        return x; // EDIT: x -> x + 1
    }
}

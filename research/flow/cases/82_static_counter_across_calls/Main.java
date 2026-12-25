public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Sequence.skip();
        Sequence.other();
        LOG.info("issued id " + Sequence.next()); // LOG
    }
}

class Sequence {
    private static int current = 100;
    private static int unrelated;

    static int next() {
        return ++current;
    }

    static void skip() {
        current += 10; // CAUSE: += 10 -> += 20
    }

    static void other() { // NOT
        unrelated++; // EDIT: unrelated++ -> unrelated--
    }
}

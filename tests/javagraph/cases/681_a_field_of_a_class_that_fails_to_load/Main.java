public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        new Source().spare(1);
        try {
            show();
        } catch (ExceptionInInitializerError e) {
        }
    }

    static void show() {
        int unused = Holder.other;
        LOG.info("loaded"); // LOG
    }
}

class Holder {
    static int ready = Meter.pick();
    static int other;
}

class Meter {
    static int kind() {
        return 1; // CAUSE: 1 -> 2
    }

    static int pick() {
        if (kind() != 1) {
            throw new IllegalStateException();
        }
        return 0;
    }
}

class Source {
    int spare(int x) { // NOT
        return x; // EDIT: x -> x + 1
    }
}

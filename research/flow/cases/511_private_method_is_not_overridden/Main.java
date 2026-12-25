public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info("n " + new Dynamic().run()); // LOG
    }
}

class Base {
    private int factory() {
        return 1; // CAUSE: return 1 -> return 3
    }

    int run() {
        return factory();
    }
}

class Dynamic extends Base {
    private int factory() { // NOT
        int n = 2; // EDIT: = 2 -> = 4
        return n;
    }
}

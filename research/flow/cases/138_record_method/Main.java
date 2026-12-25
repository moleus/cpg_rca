public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Price price = new Price(4);
        LOG.info("total " + price.total()); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

record Price(int amount) {
    int total() {
        return amount * Rates.factor();
    }
}

class Rates {
    static int factor() {
        return 3; // CAUSE: return 3 -> return 2
    }
}

import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        int total = 0;
        for (Item item : List.of(new Item(2), new Item(3))) {
            total += item.weight();
        }
        LOG.info("total " + total); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

record Item(int weight) {
    public int weight() {
        return weight * Config.unit();
    }
}

class Config {
    static int unit() {
        return 10; // CAUSE: return 10 -> return 100
    }
}

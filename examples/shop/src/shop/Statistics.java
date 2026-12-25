package shop;

import java.util.ArrayList;
import java.util.List;
import java.util.logging.Logger;

class Statistics {
    private static final Logger LOG = Logger.getLogger(Statistics.class.getName());
    private final List<String> failed = new ArrayList<>();
    private int total;

    void add(String order, boolean sent) {
        total++;
        if (!sent) {
            failed.add(order);
        }
    }

    void print() {
        LOG.info("Orders: " + total + ", failed: " + failed.size());
    }
}

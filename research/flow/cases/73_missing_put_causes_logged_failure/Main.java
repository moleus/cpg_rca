import java.util.HashMap;
import java.util.Map;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Assignments assignments = new Assignments();
        assignments.add("p0");
        assignments.addRecovered("p1");
        assignments.stats();
        try {
            int epoch = assignments.epochs.get("p1");
            LOG.info("epoch " + epoch);
        } catch (NullPointerException e) {
            LOG.error("no epoch for p1"); // LOG
        }
    }
}

class Assignments {
    final Map<String, Integer> epochs = new HashMap<>();
    int size;

    void add(String partition) {
        epochs.put(partition, 0);
    }

    void addRecovered(String partition) {
        /*fix*/ // CAUSE: /*fix*/ -> epochs.put(partition, 1);
    }

    void stats() { // NOT
        size++; // EDIT: size++ -> size--
    }
}

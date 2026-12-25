import java.util.Comparator;
import java.util.TreeMap;

public class Main {
    static final Logger LOG = new Logger();
    static int lookups;

    public static void main(String[] args) {
        TreeMap<Integer, String> priorities = new TreeMap<>(order());
        priorities.put(1, "low");
        priorities.put(5, "urgent");
        count();
        LOG.info("next=" + priorities.firstEntry().getValue()); // LOG
    }

    static Comparator<Integer> order() {
        return Comparator.reverseOrder(); // CAUSE: reverseOrder() -> naturalOrder()
    }

    static void count() { // NOT
        lookups++; // EDIT: lookups++ -> lookups--
    }
}

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Index index = new Index();
        index.add("rack1", "dn1");
        register(index);
        index.compactStats();
        LOG.info("rack1 " + index.get("rack1")); // LOG
    }

    static void register(Index index) {
        index.add("rack1", "dn7"); // CAUSE: "dn7" -> "dn8"
    }
}

class Index {
    private final Map<String, List<String>> nodes = new HashMap<>();
    private int compactions;

    void add(String rack, String node) {
        nodes.computeIfAbsent(rack, k -> new ArrayList<>()).add(node);
    }

    List<String> get(String rack) {
        return nodes.get(rack);
    }

    void compactStats() { // NOT
        compactions++; // EDIT: compactions++ -> compactions--
    }
}

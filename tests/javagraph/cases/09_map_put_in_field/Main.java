import java.util.HashMap;
import java.util.Map;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Meta meta = new Meta();
        meta.assign("t1", "b1");
        meta.assignReplica("t1", "b9");
        meta.describe("t1");
    }
}

class Meta {
    private final Map<String, String> leaders = new HashMap<>();
    private final Map<String, String> replicas = new HashMap<>();

    void assign(String topic, String broker) {
        leaders.put(topic, broker); // CAUSE: put(topic, broker) -> put(topic, topic)
    }

    void assignReplica(String topic, String broker) { // NOT
        replicas.put(topic, broker); // EDIT: put(topic, broker) -> put(broker, topic)
    }

    void describe(String topic) {
        Main.LOG.info("leader of " + topic + " is " + leaders.get(topic)); // LOG
    }
}

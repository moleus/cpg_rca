import java.util.HashMap;
import java.util.Map;

public class Main {
    public static void main(String[] args) {
        Map<Key, String> owners = new HashMap<>();
        owners.put(new Key("Topic", 0), "broker-1");
        Key probe = new Key("topic", 0);
        probe.log();
        System.out.println("owner=" + owners.get(probe)); // LOG
    }
}

class Key {
    final String topic;
    final int partition;
    int logged;

    Key(String topic, int partition) {
        this.topic = topic;
        this.partition = partition;
    }

    @Override
    public boolean equals(Object o) {
        Key other = (Key) o;
        return topic.equalsIgnoreCase(other.topic) && partition == other.partition; // CAUSE: topic.equalsIgnoreCase( -> topic.equals(
    }

    @Override
    public int hashCode() {
        return topic.toLowerCase().hashCode() + partition; // CAUSE: topic.toLowerCase() -> topic
    }

    void log() { // NOT
        logged++; // EDIT: logged++ -> logged--
    }
}

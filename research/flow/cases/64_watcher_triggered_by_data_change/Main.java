import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;

public class Main {
    public static void main(String[] args) {
        DataTree tree = new DataTree();
        tree.watch("/leader", value -> {
            System.out.println("leader changed to " + value); // LOG
        });
        tree.watch("/config", Main::reload);
        Client.publish(tree);
        Client.publishConfig(tree);
    }

    static void reload(String value) { // NOT
        String parsed = value.trim(); // EDIT: value.trim() -> value + "x"
    }
}

class DataTree {
    private final Map<String, String> data = new HashMap<>();
    private final Map<String, List<Consumer<String>>> watches = new HashMap<>();

    void watch(String path, Consumer<String> watcher) {
        watches.computeIfAbsent(path, k -> new ArrayList<>()).add(watcher);
    }

    void setData(String path, String value) {
        data.put(path, value);
        for (Consumer<String> watcher : watches.getOrDefault(path, List.of())) {
            watcher.accept(data.get(path));
        }
    }
}

class Client {
    static void publish(DataTree tree) {
        tree.setData("/leader", "server.2"); // CAUSE: "server.2" -> "server.3"
    }

    static void publishConfig(DataTree tree) {
        tree.setData("/config", "v1");
    }
}

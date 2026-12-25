import java.util.HashMap;
import java.util.Map;

public class Main {
    public static void main(String[] args) {
        LocationCache cache = new LocationCache();
        cache.load("row-1", "rs1");
        cache.onMove("row-1");
        cache.recordHit();
        cache.print("row-1");
    }
}

class LocationCache {
    private final Map<String, String> locations = new HashMap<>();
    private int hits;

    void load(String row, String server) {
        locations.put(row, server); // CAUSE: put(row, server) -> put(row, row)
    }

    void onMove(String row) {
        locations.computeIfPresent(row, (k, v) -> v + "-stale"); // CAUSE: "-stale" -> "-moved"
    }

    void recordHit() { // NOT
        hits++; // EDIT: hits++ -> hits--
    }

    void print(String row) {
        System.out.println(row + " at " + locations.get(row)); // LOG
    }
}

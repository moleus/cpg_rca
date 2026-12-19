import java.lang.reflect.Field;
import java.util.*;
import org.apache.karaf.log.core.internal.LruList;
import org.ops4j.pax.logging.spi.PaxLoggingEvent;

public class OccupancyProbe {
    static final PaxLoggingEvent event = new PaxLoggingEvent() {};
    static int paths, errors, other, failureWrite;
    static String example;
    static Field field;
    static Map<String, Integer> faults;

    static int nulls(LruList buffer) {
        int n = 0;
        for (var item : buffer.getElements(Integer.MAX_VALUE)) if (item == null) n++;
        return n;
    }

    static void traverse(int capacity, String word) throws Exception {
        LruList[] queues = {new LruList(capacity), new LruList(capacity)};
        paths++;
        String first = "none";
        for (int step = 0; step < word.length(); step++) {
            char action = word.charAt(step);
            int i = Character.isUpperCase(action) ? 0 : 1;
            var target = queues[i];
            var peer = queues[1-i];
            boolean before = field.getBoolean(target);
            int prior = nulls(target);
            int beforePeer = nulls(peer);
            if (Character.toUpperCase(action) == 'A') target.add(event);
            else target.clear();
            if (beforePeer != nulls(peer)) other++;
            if (prior == 0 && nulls(target) > 0) {
                if (first.equals("none")) first = "" + Character.toUpperCase(action) + (before ? "1" : "0");
                if (field.getBoolean(target) != before) failureWrite++;
            }
        }
        if (nulls(queues[0]) + nulls(queues[1]) > 0) {
            errors++;
            faults.merge(first, 1, Integer::sum);
            if (example.isEmpty() || word.length() < example.length()) example = word;
        }
        if (word.length() < 5)
            for (char op : "ACac".toCharArray()) traverse(capacity, word + op);
    }

    public static void main(String[] args) throws Exception {
        field = LruList.class.getDeclaredField("full");
        field.setAccessible(true);
        for (int capacity = 1; capacity <= 5; capacity++) {
            paths = errors = other = failureWrite = 0;
            example = "";
            faults = new TreeMap<>();
            traverse(capacity, "");
            System.out.printf("%d,%d,%d,%d,%d,%d,%s%n", capacity, paths, errors,
                faults.getOrDefault("C1", 0), other, failureWrite, example);
        }
    }
}

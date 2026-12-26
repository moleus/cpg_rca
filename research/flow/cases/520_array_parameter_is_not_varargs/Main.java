import java.util.HashMap;
import java.util.Map;

public class Main {
    static final Logger LOG = new Logger();

    static <T> T[] notEmpty(T[] array) {
        return notEmpty(array, "empty");
    }

    static <T> T[] notEmpty(T[] array, String message) { // NOT
        return array; // EDIT: return array -> return null
    }

    static <T extends Map<?, ?>> T notEmpty(T map) {
        return notEmpty(map, "empty");
    }

    static <T extends Map<?, ?>> T notEmpty(T map, String message) {
        return null; // CAUSE: return null -> return map
    }

    public static void main(String[] args) {
        Map<String, String> m = new HashMap<>();
        LOG.info("map " + notEmpty(m)); // LOG
    }
}

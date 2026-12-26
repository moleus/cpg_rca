import java.lang.reflect.GenericArrayType;
import java.lang.reflect.Type;

public class Main {
    static final Logger LOG = new Logger();

    static int rate(Type type, Type to) {
        return 1; // CAUSE: return 1 -> return 2
    }

    static int rate(Type type, Class<?> to) { // NOT
        return 7; // EDIT: return 7 -> return 8
    }

    static int run(Type bound, GenericArrayType to) {
        return rate(bound, to);
    }

    public static void main(String[] args) {
        LOG.info("rate " + run(String.class, null)); // LOG
    }
}

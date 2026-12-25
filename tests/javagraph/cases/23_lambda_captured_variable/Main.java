import java.util.function.Supplier;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String owner = lookupOwner();
        int unused = sideWork();
        Supplier<String> message = () -> "lock held by " + owner;
        LOG.warn(message.get()); // LOG
    }

    static String lookupOwner() {
        return "worker-5"; // CAUSE: "worker-5" -> "worker-6"
    }

    static int sideWork() { // NOT
        return 17; // EDIT: 17 -> 18
    }
}

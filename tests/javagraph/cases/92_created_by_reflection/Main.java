public class Main {
    public static void main(String[] args) throws Exception {
        Policy policy = (Policy) create(Strict.class);
        policy.log();
        System.out.println("limit=" + policy.limit()); // LOG
    }

    static Object create(Class<?> type) throws Exception {
        return type.getDeclaredConstructor().newInstance();
    }
}

interface Policy {
    int limit();

    void log();
}

class Strict implements Policy {
    private final int limit;
    private int logs;

    Strict() {
        limit = 7; // CAUSE: limit = 7 -> limit = 8
    }

    @Override
    public int limit() {
        return limit;
    }

    @Override
    public void log() { // NOT
        logs++; // EDIT: logs++ -> logs--
    }
}

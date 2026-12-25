public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String out = new Query().table(table()).limit(10).text();
        LOG.info(out); // LOG
        ping();
    }

    static String table() {
        return "users"; // CAUSE: "users" -> "orders"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Query {
    private String table;
    private int limit;

    Query table(String table) {
        this.table = table;
        return this;
    }

    Query limit(int limit) {
        this.limit = limit + 1; // CAUSE: + 1 -> + 2
        return this;
    }

    String text() {
        return table + " " + limit;
    }
}

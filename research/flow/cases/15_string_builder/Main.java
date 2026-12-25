public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        StringBuilder path = new StringBuilder("/hbase");
        StringBuilder debug = new StringBuilder();
        appendTable(path);
        appendDebug(debug);
        LOG.error("missing " + path); // LOG
    }

    static void appendTable(StringBuilder sb) {
        sb.append('/').append("meta"); // CAUSE: "meta" -> "root"
    }

    static void appendDebug(StringBuilder sb) { // NOT
        sb.append("trace"); // EDIT: "trace" -> "debug"
    }
}

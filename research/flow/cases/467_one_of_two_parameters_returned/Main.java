public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Row first = new Row(), second = new Row();
        pick(first, second).value = text();
        LOG.info(second.value); // LOG
        ping();
    }

    static Row pick(Row a, Row b) {
        return a.value.isEmpty() ? b : a;
    }

    static String text() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Row {
    String value = "";
}

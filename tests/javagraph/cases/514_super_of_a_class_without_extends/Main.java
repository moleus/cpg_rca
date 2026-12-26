import java.util.Map;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info("same " + new Pair().check()); // LOG
    }
}

class Pair implements Map.Entry<String, String> {
    public String getKey() { return "k"; }
    public String getValue() { return "v"; }
    public String setValue(String v) { return v; }

    boolean check() {
        return super.equals(this); // CAUSE: super.equals(this) -> super.equals(null)
    }
}

class Other implements Map.Entry<String, String> {
    public String getKey() { return "k"; }
    public String getValue() { return "v"; }
    public String setValue(String v) { return v; }

    @Override
    public boolean equals(Object o) { // NOT
        int n = 0; // EDIT: = 0 -> = 1
        return n > 1;
    }
}

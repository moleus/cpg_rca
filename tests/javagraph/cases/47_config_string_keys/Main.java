public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Configuration conf = new Configuration();
        new HdfsSetup().apply(conf);
        new UiSetup().apply(conf);
        new BlockWriter(conf).open();
    }
}

class Configuration {
    private final java.util.Properties values = new java.util.Properties();

    void set(String key, String value) {
        values.setProperty(key, value);
    }

    String get(String key) {
        return values.getProperty(key);
    }
}

class HdfsSetup {
    void apply(Configuration conf) {
        conf.set("dfs.replication", "1"); // CAUSE: "1" -> "3"
    }
}

class UiSetup {
    void apply(Configuration conf) { // NOT
        conf.set("ui.port", "8080"); // EDIT: "8080" -> "8081"
    }
}

class BlockWriter {
    private final Configuration conf;

    BlockWriter(Configuration conf) {
        this.conf = conf;
    }

    void open() {
        Main.LOG.info("replication=" + conf.get("dfs.replication")); // LOG
    }
}

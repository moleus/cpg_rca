public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        try {
            Config config = load();
            config.describe();
            Validator.check(config);
            LOG.info("started"); // LOG
        } catch (IllegalStateException e) {
            giveUp();
        }
    }

    static Config load() {
        Config config = new Config();
        config.replication = 3; // CAUSE: = 3 -> = 0
        return config;
    }

    static void giveUp() {
    }
}

class Config {
    int replication;
    int described;

    void describe() { // NOT
        described = 1; // EDIT: = 1 -> = 2
    }
}

class Validator {
    static void check(Config config) {
        if (config.replication < 1) { // CAUSE: < 1 -> < 4
            throw new IllegalStateException("bad replication");
        }
    }
}

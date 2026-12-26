public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info("size " + Sized.DEFAULT); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

@interface Sized {
    int DEFAULT = Config.size();
}

class Config {
    static int size() {
        return 5; // CAUSE: return 5 -> return 6
    }
}

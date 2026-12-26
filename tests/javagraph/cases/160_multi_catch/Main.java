public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        try {
            fail();
        } catch (Missing | Broken e) {
            LOG.info("code " + e.code()); // LOG
        }
        ping();
    }

    static void fail() throws Missing, Broken {
        if (kind() == 1) {
            throw new Missing();
        }
        throw new Broken();
    }

    static int kind() {
        return 2;
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Failure extends Exception {
    int code() {
        return 0;
    }
}

class Missing extends Failure {
}

class Broken extends Failure {
    @Override
    int code() {
        return 50; // CAUSE: return 50 -> return 51
    }
}

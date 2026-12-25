public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info("n " + PERMISSION.find(1)); // LOG
    }
}

class PERMISSION {
    static int find(int code) {
        return code; // CAUSE: return code -> return 0
    }
}

class OTHER {
    static int find(int code) { // NOT
        int n = -code; // EDIT: = -code -> = code
        return n;
    }
}

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        int steps = 0;
        outer:
        for (int i = 0; i < 4; i++) {
            for (int j = 0; j < 4; j++) {
                if (skip(j)) {
                    continue outer;
                }
                steps++;
            }
        }
        LOG.info("steps " + steps); // LOG
        ping();
    }

    static boolean skip(int j) {
        return j == 2; // CAUSE: j == 2 -> j == 3
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

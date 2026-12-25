public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        int steps = 0;
        outer:
        for (int i = 0; i < 4; i++) {
            for (int j = 0; j < 4; j++) {
                steps++;
                if (found(i, j)) {
                    break outer;
                }
            }
        }
        LOG.info("steps " + steps); // LOG
        ping();
    }

    static boolean found(int i, int j) {
        return i == 1 && j == 1; // CAUSE: j == 1 -> j == 2
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

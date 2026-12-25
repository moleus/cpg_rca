public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        record Point(int x, int y) {
            int sum() {
                return x + y + Main.bias();
            }
        }
        Point point = new Point(first(), 2);
        LOG.info("sum " + point.sum()); // LOG
        ping();
    }

    static int first() {
        return 1; // CAUSE: return 1 -> return 4
    }

    static int bias() {
        return 10; // CAUSE: return 10 -> return 20
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

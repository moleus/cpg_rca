public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        try {
            make(4);
            check(args.length);
        } catch (RuntimeException e) {
            LOG.info("failed: " + e.getMessage()); // LOG
        }
    }

    static void check(int count) {
        if (count < 1) { // CAUSE: count < 1 -> count < 0
            throw new IllegalStateException("no arguments");
        }
        LOG.warn("fine");
    }

    static Shape make(int size) { // NOT
        return new Shape(size + 1) { // EDIT: size + 1 -> size + 2
            int area() {
                return size / zero;
            }

            int width() {
                return size / zero;
            }

            int height() {
                return size / zero;
            }

            int depth() {
                return size / zero;
            }

            int weight() {
                return size / zero;
            }
        };
    }
}

abstract class Shape {
    final int size;
    int zero;

    Shape(int size) {
        this.size = size;
    }

    abstract int area();

    abstract int width();

    abstract int height();

    abstract int depth();

    abstract int weight();
}

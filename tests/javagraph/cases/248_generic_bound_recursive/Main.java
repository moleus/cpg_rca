public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Version max = max(new Version(1), new Version(minor()));
        LOG.info("max " + max.number); // LOG
        ping();
    }

    static <T extends Comparable<T>> T max(T a, T b) {
        return a.compareTo(b) >= 0 ? a : b;
    }

    static int minor() {
        return 2;
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Version implements Comparable<Version> {
    final int number;

    Version(int number) {
        this.number = number;
    }

    public int compareTo(Version other) {
        return number - other.number; // CAUSE: number - other.number -> other.number - number
    }
}

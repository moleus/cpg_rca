public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Matrix<Big> matrix = new Matrix<>();
        Big[] a = {new Big(1), new Big(2), new Big(3)};
        ping();
        LOG.info("v " + matrix.run(a).v); // LOG
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Matrix<T extends Element<T>> {
    T run(T[] a) {
        return a[0].multiply(a[1]).add(a[2]);
    }
}

interface Element<T> {
    T add(T other);
    T multiply(T other);
}

class Big implements Element<Big> {
    final int v;

    Big(int v) {
        this.v = v;
    }

    public Big add(Big other) {
        return other; // CAUSE: return other -> return this
    }

    public Big multiply(Big other) {
        return this;
    }
}

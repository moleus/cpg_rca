public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Sum<Big> sum = new Sum<>();
        LOG.info("v " + sum.run(new Big(1), new Big(2)).v); // LOG
    }
}

class Sum<T extends Element<T>> {
    T run(T a, T b) {
        return a.add(b);
    }
}

interface Element<T> {
    T add(T other);
}

class Big implements Element<Big> {
    final int v;

    Big(int v) {
        this.v = v;
    }

    public Big add(Big other) {
        return other; // CAUSE: return other -> return this
    }

    public Big add(java.math.BigInteger other) { // NOT
        return null; // EDIT: return null -> return this
    }
}

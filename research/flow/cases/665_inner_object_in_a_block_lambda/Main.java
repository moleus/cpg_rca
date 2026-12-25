import java.util.function.Supplier;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Supplier<Integer> value = () -> {
            Size size = new Size();
            return size.new Inner().read();
        };
        LOG.info("v " + value.get()); // LOG
    }
}

class Size {
    int base = 2;

    class Inner {
        int read() {
            return base + 1; // CAUSE: base + 1 -> base + 2
        }
    }
}

class Other {
    int read() { // NOT
        return 9; // EDIT: return 9 -> return 8
    }
}

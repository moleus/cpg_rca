import java.util.function.Consumer;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Source source = new Source();
        Consumer<String> task = name -> {
            int sum = 0;
            for (int i = 0; i < 3; i++) {
                if (i == source.last()) {
                    break;
                }
                sum += 1;
            }
            LOG.info("sum " + sum + name); // LOG
        };
        task.accept("b");
        new Source().spare(1);
    }
}

class Source {
    int last() {
        return 2; // CAUSE: 2 -> 1
    }

    int spare(int x) { // NOT
        return x; // EDIT: x -> x + 1
    }
}

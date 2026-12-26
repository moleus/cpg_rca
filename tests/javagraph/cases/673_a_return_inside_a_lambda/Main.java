import java.util.function.Consumer;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Source source = new Source();
        Consumer<String> task = name -> {
            if (source.first() < 4) {
                return;
            }
            LOG.info("first " + name); // LOG
        };
        task.accept("a");
        new Source().spare(1);
    }
}

class Source {
    int first() {
        return 7; // CAUSE: 7 -> 1
    }

    int spare(int x) { // NOT
        return x; // EDIT: x -> x + 1
    }
}

import java.util.ArrayList;
import java.util.List;

public class Main {
    static final Logger LOG = new Logger();

    static int run() {
        return 3; // CAUSE: 3 -> 4
    }

    static int add(int a) {
        List<Integer> state = new ArrayList<>() {{
            add(run());
        }};
        return state.get(0) + a;
    }

    public static void main(String[] args) {
        new Source().spare(1);
        LOG.info("sum " + add(7)); // LOG
    }
}

class Source {
    int spare(int x) { // NOT
        return x; // EDIT: x -> x + 1
    }
}

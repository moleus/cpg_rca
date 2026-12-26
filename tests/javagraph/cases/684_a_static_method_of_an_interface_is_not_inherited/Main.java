import java.util.ArrayList;
import java.util.List;

public class Main {
    static final Logger LOG = new Logger();

    static int of() {
        return 3; // CAUSE: 3 -> 4
    }

    public static void main(String[] args) {
        new Source().spare(1);
        List<Integer> state = new ArrayList<>() {{
            add(of());
        }};
        LOG.info("first " + state.get(0)); // LOG
    }
}

class Source {
    int spare(int x) { // NOT
        return x; // EDIT: x -> x + 1
    }
}

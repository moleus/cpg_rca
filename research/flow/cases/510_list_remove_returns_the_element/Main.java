import java.util.ArrayList;
import java.util.List;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<String> names = new ArrayList<>(List.of("a"));
        LOG.info(new Text().append(names.remove(0))); // LOG
    }
}

class Text {
    String append(Object o) {
        return "o " + o; // CAUSE: "o " -> "p "
    }

    String append(boolean b) { // NOT
        return "b " + b; // EDIT: "b " -> "c "
    }
}

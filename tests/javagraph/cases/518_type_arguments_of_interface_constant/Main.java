import java.util.List;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        new Printer().size();
        LOG.info("size " + Registry.HANDLERS.get(0).size()); // LOG
    }
}

interface Registry {
    List<Handler> HANDLERS = List.of(new Handler());
}

class Handler {
    int size() {
        return 4; // CAUSE: 4 -> 5
    }
}

class Printer {
    int size() { // NOT
        return 80; // EDIT: 80 -> 90
    }
}

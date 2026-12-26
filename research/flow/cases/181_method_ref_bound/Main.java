import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<String> names = new ArrayList<>();
        collect(names);
        Printer printer = new Printer();
        names.forEach(printer::print);
        ping();
    }

    static void collect(List<String> names) {
        names.add(source());
    }

    static String source() {
        return "ann"; // CAUSE: "ann" -> "bob"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Printer {
    void print(String name) {
        Main.LOG.info(name); // LOG
    }
}

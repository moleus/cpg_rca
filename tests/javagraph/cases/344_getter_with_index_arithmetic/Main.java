import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Grid g = new Grid();
        g.cell(0, 1).add(source());
        show(g);
        ping();
    }

    static void show(Grid g) {
        LOG.info("" + g.cells[1]); // LOG
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Grid {
    final int width = 2;
    final List<String>[] cells = new List[] {new ArrayList<String>(), new ArrayList<String>()};

    List<String> cell(int i, int j) {
        return cells[i * width + j];
    }
}

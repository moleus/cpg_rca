public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Line line = new Line("p", "q", "r", last());
        LOG.info(line.words[3]); // LOG
        ping();
    }

    static String last() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Line {
    final String[] words;

    Line(String head, String... words) {
        this.words = new String[] {head, words[0], words[1], words[2]};
    }
}

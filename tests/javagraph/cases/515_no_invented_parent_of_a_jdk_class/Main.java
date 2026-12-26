import java.util.StringTokenizer;
import java.util.logging.Formatter;
import java.util.logging.LogRecord;

public class Main {
    static final Logger LOG = new Logger();
    static int seen;

    public static void main(String[] args) {
        StringTokenizer words = new StringTokenizer("a b");
        String text = "";
        while (words.hasMoreTokens()) {
            text += words.nextToken(); // CAUSE: += words.nextToken() -> += words.nextToken().toUpperCase()
        }
        LOG.info(text); // LOG
    }
}

class Fake extends Formatter {
    public String format(LogRecord r) { return ""; }

    public boolean hasMoreTokens() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
        return n > 1;
    }

    public String nextToken() { // NOT
        Main.seen = 1; // EDIT: = 1 -> = 2
        return "";
    }
}

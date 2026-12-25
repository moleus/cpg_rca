import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Deque<String> segments = new ArrayDeque<>();
        roll(segments);
        roll2(segments);
        Iterator<String> it = segments.iterator();
        String oldest = it.next();
        note(oldest);
        LOG.info("oldest=" + oldest); // LOG
    }

    static void roll(Deque<String> segments) {
        segments.addFirst("seg-1"); // CAUSE: "seg-1" -> "seg-0"
    }

    static void roll2(Deque<String> segments) {
        segments.addLast("seg-2");
    }

    static void note(String segment) { // NOT
        String copy = segment + "!"; // EDIT: "!" -> "?"
    }
}

import java.util.Formattable;
import java.util.Formatter;

public class Main {
    public static void main(String[] args) {
        String text = String.format("price %s", new Price());
        System.out.println(text); // LOG
    }
}

class Price implements Formattable {
    static int seen;

    public void formatTo(Formatter formatter, int flags, int width, int precision) {
        if (Rules.exact()) {
            formatter.format("10.00");
        } else {
            formatter.format("10");
        }
        count();
    }

    static void count() { // NOT
        seen++; // EDIT: seen++ -> seen--
    }
}

class Rules {
    static boolean exact() {
        return true; // CAUSE: true -> false
    }
}

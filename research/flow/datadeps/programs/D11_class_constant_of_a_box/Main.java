import java.util.TimerTask;

public class Main {
    public static void main(String[] args) {
        System.out.println(new Report().size()); // LOG
    }
}

class Report extends TimerTask {
    static int made;

    String size() {
        return line("size", Long.TYPE);
    }

    String line(String name, Class<?> type) {
        count();
        return name + " " + type + Text.end();
    }

    @Override
    public void run() {
        count();
    }

    static void count() { // NOT
        made++; // EDIT: made++ -> made--
    }
}

class Text {
    static String end() {
        return "!"; // CAUSE: "!" -> "?"
    }
}

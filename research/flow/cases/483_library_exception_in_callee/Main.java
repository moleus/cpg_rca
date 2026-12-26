public class Main {
    public static void main(String[] args) {
        String result = "ok";
        try {
            Port.check();
        } catch (NumberFormatException e) {
            result = "bad port";
        }
        System.out.println(result); // LOG
    }
}

class Port {
    static int last;

    static void check() {
        last = Integer.parseInt(text());
        reset();
    }

    static String text() {
        return "80a"; // CAUSE: "80a" -> "80"
    }

    static void reset() { // NOT
        last = 0; // EDIT: 0 -> 1
    }
}

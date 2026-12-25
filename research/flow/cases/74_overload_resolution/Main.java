public class Main {
    public static void main(String[] args) {
        long id = nextId();
        System.out.println(Formatter.format(id)); // LOG
    }

    static long nextId() {
        return 41L; // CAUSE: 41L -> 42L
    }
}

class Formatter {
    static String format(long value) {
        return "id-" + value; // CAUSE: "id-" -> "seq-"
    }

    static String format(String value) { // NOT
        return "name-" + value; // EDIT: "name-" -> "n-"
    }
}

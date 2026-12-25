import java.util.Map;

public class Main {
    public static void main(String[] args) {
        System.out.println(name(Character.toChars(65)) + size(System.getenv())); // LOG
    }

    static String name(char[] letters) {
        return "many"; // CAUSE: many -> all
    }

    static String name(char letter) { // NOT
        return "one"; // EDIT: one -> two
    }

    static int size(Map<String, String> all) {
        return 1; // CAUSE: 1 -> 2
    }

    static int size(String text) { // NOT
        return 3; // EDIT: 3 -> 4
    }
}

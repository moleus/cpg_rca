public class Main {
    public static void main(String[] args) {
        String result = "ok";
        try {
            Names.first();
        } catch (NullPointerException e) {
            result = "no name";
        }
        System.out.println(result); // LOG
    }
}

class Names {
    static int length;

    static void first() {
        length = find().length();
        reset();
    }

    static String find() {
        return null; // CAUSE: null -> "x"
    }

    static void reset() { // NOT
        length = 0; // EDIT: 0 -> 1
    }
}

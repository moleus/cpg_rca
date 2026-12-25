public class Main {
    static int made = 0;

    public static void main(String[] args) {
        int code = switch (Color.RED) {
            case RED -> 1;
            default -> 0;
        };
        idle(code);
        System.out.println("made " + made); // LOG
    }

    static void idle(int code) { // NOT
        int n = code; // EDIT: = code -> = 7
    }

    static int never(Size size) {
        return switch (size) {
            case SMALL -> 1;
            default -> 0;
        };
    }
}

enum Color { RED, BLUE }

enum Size {
    SMALL, LARGE;

    Size() {
        Main.made += 1; // CAUSE: += 1 -> += 2
    }
}

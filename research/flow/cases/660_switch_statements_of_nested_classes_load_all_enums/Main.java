public class Main {
    static int made = 0;

    public static void main(String[] args) {
        new First().run(Color.RED);
        System.out.println("made " + made); // LOG
        idle();
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }

    static class First {
        void run(Color color) {
            switch (color) {
                case RED -> Main.made += 0;
                default -> Main.made += 100;
            }
        }
    }

    static class Second {
        void run(Size size) {
            switch (size) {
                case SMALL:
                    Main.made += 100;
                    break;
                default:
                    break;
            }
        }
    }
}

enum Color { RED, BLUE }

enum Size {
    SMALL, LARGE;

    Size() {
        Main.made += 1; // CAUSE: += 1 -> += 2
    }
}

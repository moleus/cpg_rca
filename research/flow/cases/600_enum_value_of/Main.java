public class Main {
    public static void main(String[] args) {
        System.out.println("weight " + Level.valueOf("HIGH").weight); // LOG
        idle();
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

enum Level {
    LOW(1), HIGH(5);

    final int weight;

    Level(int start) {
        weight = start * 2; // CAUSE: * 2 -> * 3
    }
}

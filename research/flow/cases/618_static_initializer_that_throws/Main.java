public class Main {
    public static void main(String[] args) {
        try {
            Report.print();
        } catch (ExceptionInInitializerError e) {
        }
        idle();
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Report {
    static {
        if (false) { // CAUSE: false -> true
            throw new IllegalStateException("closed");
        }
    }

    static void print() {
        System.out.println("ready"); // LOG
    }
}

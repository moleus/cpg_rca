public class Main {
    public static void main(String[] args) {
        StringBuilder text = new StringBuilder();
        text.append("n=").append(size());
        System.out.println(text); // LOG
        idle();
    }

    static int size() {
        return 4; // CAUSE: 4 -> 5
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

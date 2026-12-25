public class Main {
    static String status;

    public static void main(String[] args) {
        begin();
        System.out.println("status=" + status); // LOG
        finish();
    }

    static void begin() {
        status = "RUNNING"; // CAUSE: "RUNNING" -> "STARTING"
    }

    static void finish() { // NOT
        status = "DONE"; // EDIT: "DONE" -> "FAILED"
    }
}

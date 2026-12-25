import java.io.IOException;

public class Main {
    public static void main(String[] args) {
        try {
            open();
        } catch (RuntimeException e) {
            System.out.println("failed: " + e.getMessage() + " / " + e.getCause().getMessage()); // LOG
        }
    }

    static void open() {
        try {
            readHeader();
        } catch (IOException e) {
            throw new RuntimeException("cannot open " + logName(), e);
        }
    }

    static String logName() {
        return "edits_07"; // CAUSE: "edits_07" -> "edits_08"
    }

    static void readHeader() throws IOException {
        int magic = 13; // CAUSE: = 13 -> = 14
        cleanup();
        throw new IOException("bad magic " + magic);
    }

    static void cleanup() { // NOT
        int released = 1; // EDIT: = 1 -> = 2
    }
}

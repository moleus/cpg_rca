import java.io.PrintWriter;
import java.io.StringWriter;

public class Main {
    static int calls;

    public static void main(String[] args) {
        StringWriter out = new StringWriter();
        header(new PrintWriter(out));
        idle();
        System.out.println("text=" + out); // LOG
    }

    static void header(PrintWriter pw) {
        pw.print("usage"); // CAUSE: "usage" -> "help"
        pw.flush();
    }

    static void idle() { // NOT
        calls++; // EDIT: calls++ -> calls--
    }
}

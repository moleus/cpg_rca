import java.io.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) throws IOException {
        BufferedReader in = new BufferedReader(new StringReader("h\na\nb"));
        String head = Header.read(in);
        show(in, head.length());
        ping();
    }

    static void show(BufferedReader in, int size) throws IOException {
        LOG.info(in.readLine()); // LOG
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Header {
    static String read(BufferedReader in) throws IOException {
        String line = in.readLine();
        return more() ? line + in.readLine() : line;
    }

    static boolean more() {
        return false; // CAUSE: false -> true
    }
}

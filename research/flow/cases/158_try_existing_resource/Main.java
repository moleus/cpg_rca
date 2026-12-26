public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Buffer buffer = new Buffer();
        try (buffer) {
            buffer.add("a");
        }
        LOG.info(Buffer.flushed); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Buffer implements AutoCloseable {
    static String flushed = "nothing";
    String content = "";

    void add(String s) {
        content += s;
    }

    @Override
    public void close() {
        flushed = content + Format.suffix();
    }
}

class Format {
    static String suffix() {
        return ";"; // CAUSE: ";" -> "."
    }
}

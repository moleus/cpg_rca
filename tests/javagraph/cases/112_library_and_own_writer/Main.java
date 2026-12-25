import java.io.IOException;
import java.io.StringWriter;
import java.io.Writer;

public class Main {
    static String escape(String text) throws IOException {
        StringWriter out = new StringWriter();
        escape(out, text);
        return out.toString();
    }

    static void escape(Writer out, String text) throws IOException {
        for (char c : text.toCharArray()) {
            out.write(c == '<' ? "&lt;" : String.valueOf(c)); // CAUSE: "&lt;" -> "&gt;"
        }
    }

    static void silent(Writer out) throws IOException { // NOT
        out.flush(); // EDIT: out.flush() -> out.close()
    }

    public static void main(String[] args) throws IOException {
        Writer own = new CountingWriter();
        own.write("x");
        String result = escape("a<b");
        System.out.println("text=" + result); // LOG
    }
}

class CountingWriter extends Writer {
    int count;

    @Override
    public void write(char[] buffer, int from, int size) {
        count += size;
    }

    @Override
    public void write(String text) {
        count += text.length();
    }

    @Override
    public void flush() {
    }

    @Override
    public void close() {
    }
}

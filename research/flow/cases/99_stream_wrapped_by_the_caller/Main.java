import java.io.BufferedReader;
import java.io.IOException;
import java.io.Reader;
import java.io.StringReader;

public class Main {
    public static void main(String[] args) throws IOException {
        Reader reader = new BufferedReader(new Upper(new StringReader("abc")));
        Parser parser = new Parser(reader);
        System.out.println("line=" + parser.line()); // LOG
    }
}

class Parser {
    private final Reader reader;

    Parser(Reader reader) {
        this.reader = reader;
    }

    String line() throws IOException {
        StringBuilder out = new StringBuilder();
        int c;
        while ((c = reader.read()) >= 0) {
            out.append((char) c);
        }
        return out.toString();
    }
}

class Upper extends Reader {
    private final Reader in;
    int closed;

    Upper(Reader in) {
        this.in = in;
    }

    @Override
    public int read(char[] buffer, int from, int size) throws IOException {
        int n = in.read(buffer, from, size);
        for (int i = from; i < from + n; i++) {
            buffer[i] = Character.toUpperCase(buffer[i]); // CAUSE: toUpperCase -> toLowerCase
        }
        return n;
    }

    int state() { // NOT
        return closed; // EDIT: closed -> closed + 1
    }

    @Override
    public void close() {
        closed++;
    }
}

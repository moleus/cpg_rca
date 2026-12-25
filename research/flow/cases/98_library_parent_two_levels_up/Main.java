import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;

public class Main {
    static int copy(InputStream in) throws IOException {
        int total = 0;
        int n;
        while ((n = in.read()) >= 0) {
            total += n;
        }
        return total;
    }

    public static void main(String[] args) throws IOException {
        System.out.println("total=" + copy(new TarStream(new ByteArrayInputStream(new byte[] {1, 2, 3})))); // LOG
    }
}

abstract class ArchiveStream extends InputStream {
    int count;
}

class TarStream extends ArchiveStream {
    final InputStream source;

    TarStream(InputStream source) {
        this.source = source;
    }

    @Override
    public int read() throws IOException {
        int b = source.read();
        return b < 0 ? b : b * 2; // CAUSE: b * 2 -> b * 3
    }

    int entries() { // NOT
        return count; // EDIT: count -> count + 1
    }
}

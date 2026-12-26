import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.zip.InflaterInputStream;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) throws IOException {
        ping();
        LOG.info("got " + first(new Fixed(new ByteArrayInputStream(new byte[0])))); // LOG
    }

    static int first(InputStream in) throws IOException {
        in.markSupported();
        in.skip(0);
        in.mark(0);
        return in.read();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Fixed extends InflaterInputStream {
    Fixed(InputStream in) {
        super(in);
    }

    @Override
    public int read() {
        return 1; // CAUSE: return 1 -> return 2
    }
}

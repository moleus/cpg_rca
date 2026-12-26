import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) throws IOException {
        ping();
        LOG.info("n " + new Wrapper(new A1()).available()); // LOG
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Wrapper extends FilterInputStream {
    Wrapper(InputStream s) {
        super(s);
    }

    @Override
    public int available() throws IOException {
        return in.available();
    }
}

class A1 extends InputStream {
    public int read() { return 0; }
    public int available() {
        return 1; // CAUSE: return 1 -> return 9
    }
}

class A2 extends InputStream {
    public int read() { return 0; }
    public int available() { return 2; }
}

class A3 extends InputStream {
    public int read() { return 0; }
    public int available() { return 3; }
}

class A4 extends InputStream {
    public int read() { return 0; }
    public int available() { return 4; }
}

class A5 extends InputStream {
    public int read() { return 0; }
    public int available() { return 5; }
}

class A6 extends InputStream {
    public int read() { return 0; }
    public int available() { return 6; }
}

class A7 extends InputStream {
    public int read() { return 0; }
    public int available() { return 7; }
}

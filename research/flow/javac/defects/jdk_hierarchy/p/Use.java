package p;

import java.io.InputStream;
import java.util.zip.InflaterInputStream;

class Use {
    void run(InputStream in) throws Exception { in.close(); }
}

class Closing extends InflaterInputStream {
    Closing(InputStream in) { super(in); }
    @Override public void close() { }
}

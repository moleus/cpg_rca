package p;

import java.io.FilterInputStream;
import java.io.InputStream;

class Use extends FilterInputStream {
    Use(InputStream s) { super(s); }
    @Override public int available() throws java.io.IOException { return in.available(); }
}
class A1 extends InputStream { public int read() { return 0; } public int available() { return 1; } }
class A2 extends InputStream { public int read() { return 0; } public int available() { return 2; } }
class A3 extends InputStream { public int read() { return 0; } public int available() { return 3; } }
class A4 extends InputStream { public int read() { return 0; } public int available() { return 4; } }
class A5 extends InputStream { public int read() { return 0; } public int available() { return 5; } }
class A6 extends InputStream { public int read() { return 0; } public int available() { return 6; } }

package p;

import java.io.RandomAccessFile;

class Use {
    int run(RandomAccessFile file, byte[] to) throws Exception {
        file.seek(0);
        file.close();
        return file.read();
    }
}

class Stream extends java.io.InputStream {
    public int read() { return 0; }
    public void close() { }
    void seek(long to) { }
}

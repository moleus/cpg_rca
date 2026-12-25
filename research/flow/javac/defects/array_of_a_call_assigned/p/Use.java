package p;

class Use {
    int[] data = new int[1];
    int[] data() { return data; }
    void run() { data()[0] = 1; }
}

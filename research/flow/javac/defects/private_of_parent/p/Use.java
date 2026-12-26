package p;

class Reader {
    private void push(int n) { }
}

class TreeReader extends Reader {
    void run(java.util.Iterator<?> it) { push(it.next()); }
    void push(Object o) { }
}

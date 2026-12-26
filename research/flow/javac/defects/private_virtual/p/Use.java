package p;

class Use {
    private int factory() { return 1; }
    int run() { return factory(); }
}

class Dynamic extends Use {
    private int factory() { return 2; }
}

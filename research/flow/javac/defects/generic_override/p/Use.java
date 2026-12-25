package p;

class Use<T extends Element<T>> {
    T run(T a, T b) { return a.add(b); }
}

interface Element<T> { T add(T other); }

class Big implements Element<Big> {
    public Big add(Big other) { return this; }
    public Big add(java.math.BigInteger other) { return this; }
}

package p;

class Use<T extends Element<T>> {
    T run(T[] a) { return a[0].multiply(a[1]).add(a[2]); }
}

interface Element<T> { T add(T other); T multiply(T other); }

class Big implements Element<Big> {
    public Big add(Big other) { return this; }
    public Big multiply(Big other) { return this; }
}

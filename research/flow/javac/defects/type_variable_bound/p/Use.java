package p;

import java.util.Collection;
import java.util.Map;

class Use {
    static <T> void check(T[] items, String m, Object... values) { }
    static <T extends Collection<?>> void check(T items, String m, Object... values) { }
    static <T extends Map<?, ?>> void check(T items, String m, Object... values) { }
    static <T> void check(T[] items) { }
    static <T extends Collection<?>> int run(T items) { check(items, "x"); return items.size(); }
}

class Unrelated { int size() { return 0; } }

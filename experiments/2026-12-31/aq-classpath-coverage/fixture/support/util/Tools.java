package util;

import port.Named;

public final class Tools {
    public static String label(String s) { return s; }
    public static Object label(Object x) { return x; }
    public static <T> T copy(T x) { return x; }
    public static Named wrap(Named service) { return service; }
}

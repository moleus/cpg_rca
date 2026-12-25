import java.lang.reflect.*; import java.util.*;
/** Prints the result type of every public method of common JDK classes, with Key, Item, Third for the type variables of the class: input of library.py. */
public class Library {
    static final String[] T = """
java.util.List java.util.ArrayList java.util.LinkedList java.util.Vector java.util.Stack java.util.Set java.util.HashSet java.util.LinkedHashSet java.util.TreeSet java.util.SortedSet java.util.NavigableSet java.util.EnumSet
java.util.Queue java.util.Deque java.util.ArrayDeque java.util.PriorityQueue java.util.Collection java.lang.Iterable java.util.Iterator java.util.ListIterator java.util.Map java.util.HashMap java.util.LinkedHashMap java.util.TreeMap
java.util.SortedMap java.util.NavigableMap java.util.Hashtable java.util.Map$Entry java.util.Optional java.util.stream.Stream java.util.stream.IntStream java.util.function.Supplier java.util.function.Function java.util.function.UnaryOperator
java.util.function.BinaryOperator java.util.function.BiFunction java.util.function.Predicate java.util.function.Consumer java.util.concurrent.Callable java.util.concurrent.Future java.util.concurrent.CompletableFuture
java.util.concurrent.CompletionStage java.util.concurrent.ExecutorService java.util.concurrent.ConcurrentHashMap java.util.concurrent.ConcurrentMap java.util.concurrent.CopyOnWriteArrayList java.util.concurrent.BlockingQueue
java.util.concurrent.LinkedBlockingQueue java.util.concurrent.ConcurrentLinkedQueue java.util.concurrent.atomic.AtomicReference java.util.concurrent.atomic.AtomicInteger java.util.concurrent.atomic.AtomicLong java.lang.ThreadLocal
java.lang.ref.WeakReference java.lang.ref.SoftReference java.lang.String java.lang.StringBuilder java.lang.Class java.lang.reflect.Method java.lang.reflect.Field java.lang.reflect.Constructor java.lang.Thread java.lang.Throwable
java.lang.Integer java.lang.Long java.lang.Double java.lang.Character java.lang.Boolean java.math.BigDecimal java.math.BigInteger java.io.File java.util.Scanner java.util.Random java.util.StringJoiner java.util.regex.Matcher java.util.regex.Pattern
java.util.Properties java.util.BitSet java.util.UUID java.nio.file.Path java.io.BufferedReader java.nio.ByteBuffer java.util.EnumMap""".trim().split("\\s+");
    static String show(Type t, Map<String,String> m) {
        if (t instanceof Class<?> c) return c.isArray() ? show(c.getComponentType(), m) + "[]" : c.getSimpleName();
        if (t instanceof GenericArrayType a) return show(a.getGenericComponentType(), m) + "[]";
        if (t instanceof TypeVariable<?> v) return v.getGenericDeclaration() instanceof Method ? "?" + v : m.getOrDefault(v.toString(), "?" + v);
        if (t instanceof WildcardType w) return show(w.getLowerBounds().length > 0 ? w.getLowerBounds()[0] : w.getUpperBounds()[0], m);
        ParameterizedType p = (ParameterizedType) t; StringJoiner j = new StringJoiner(",", "<", ">");
        for (Type x : p.getActualTypeArguments()) j.add(show(x, m));
        return ((Class<?>) p.getRawType()).getSimpleName() + j;
    }
    static Map<String,String> up(Class<?> c, Class<?> goal, Map<String,String> m) {        // type variables of the class that declares the method
        if (c == goal) return m;
        List<Type> ups = new ArrayList<>(List.of(c.getGenericInterfaces())); if (c.getGenericSuperclass() != null) ups.add(c.getGenericSuperclass());
        for (Type t : ups) {
            Class<?> r = (Class<?>) (t instanceof ParameterizedType p ? p.getRawType() : t);
            if (!goal.isAssignableFrom(r)) continue;
            Map<String,String> n = new HashMap<>();
            if (t instanceof ParameterizedType p) for (int i = 0; i < r.getTypeParameters().length; i++) n.put(r.getTypeParameters()[i].toString(), show(p.getActualTypeArguments()[i], m));
            return up(r, goal, n);
        }
        return Map.of();
    }
    public static void main(String[] a) throws Exception {
        String[] names = {"Key", "Item", "Third"};
        for (String n : T) {
            Class<?> c = Class.forName(n); var ps = c.getTypeParameters(); Map<String,String> m = new HashMap<>(); String args = "";
            for (int i = 0; i < ps.length; i++) { String x = ps.length == 1 ? "Item" : names[i]; m.put(ps[i].toString(), x); args += (i > 0 ? "," : "") + x; }
            for (Method f : c.getMethods()) {
                if (f.isBridge() || f.isSynthetic() || f.getReturnType() == void.class || f.getDeclaringClass() == Object.class) continue;
                Map<String,String> own = up(c, f.getDeclaringClass(), m); StringJoiner j = new StringJoiner(";");
                for (Type t : f.getGenericParameterTypes()) j.add(show(t, own));
                System.out.println(c.getSimpleName() + (args.isEmpty() ? "" : "<" + args + ">") + "\t" + (Modifier.isStatic(f.getModifiers()) ? "static" : "") + "\t" + f.getName() + "\t" + j + "\t" + show(f.getGenericReturnType(), own));
            }
        }
    }
}

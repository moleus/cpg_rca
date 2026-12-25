import java.lang.reflect.*; import java.util.*;
/** Prints the public methods of the named classes: class, name, parameters, result. -DK, -DV: what stands for the type variables. Input of calls.py. */
public class Methods {
    static final String K = System.getProperty("K", "String"), V = System.getProperty("V", "Integer");
    static String show(Type t, Map<String,String> m) {
        if (t instanceof Class<?> c) return c.isArray() ? show(c.getComponentType(), m) + "[]" : c.getSimpleName();
        if (t instanceof GenericArrayType a) return show(a.getGenericComponentType(), m) + "[]";
        if (t instanceof TypeVariable<?> v) return m.getOrDefault(v.toString(), V);
        if (t instanceof WildcardType w) return show(w.getLowerBounds().length > 0 ? w.getLowerBounds()[0] : w.getUpperBounds()[0], m);
        ParameterizedType p = (ParameterizedType) t; StringJoiner j = new StringJoiner(",", "<", ">");
        for (Type x : p.getActualTypeArguments()) j.add(show(x, m));
        return ((Class<?>) p.getRawType()).getSimpleName() + j;
    }
    public static void main(String[] a) throws Exception {
        for (String n : a) {
            boolean utility = n.startsWith("static:"); Class<?> c = Class.forName(n.replace("static:", ""));
            for (Method f : c.getMethods()) {
                if (f.isSynthetic() || f.getDeclaringClass() == Object.class || Modifier.isStatic(f.getModifiers()) != utility) continue;
                Map<String,String> m = Map.of("K", K, "V", V); StringJoiner j = new StringJoiner(";");
                for (Type t : f.getGenericParameterTypes()) j.add(show(t, m));
                System.out.println((utility ? "static:" : "") + c.getSimpleName() + "\t" + f.getName() + "\t" + j + "\t" + (f.getGenericReturnType() instanceof TypeVariable<?> ? V : f.getReturnType().getSimpleName()));
            }
        }
    }
}

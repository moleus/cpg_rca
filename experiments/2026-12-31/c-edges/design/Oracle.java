import java.lang.reflect.*;
import java.nio.file.*;
import java.util.*;
import java.util.stream.*;

// Evaluation only. Bind the real Java calls under one held-out profile.
class Oracle {
    static String profile;
    static List<Class<?>> classes = new ArrayList<>();
    static Map<String,String> values = new HashMap<>();

    static <T> T one(Stream<T> choices) {
        List<T> all = choices.toList();
        if (all.size() != 1) throw new IllegalStateException("Choices " + all);
        return all.get(0);
    }
    static boolean active(Profile p) {return p == null || profile.equals(p.value());}
    static String invoke(String ref) {
        try {
            String[] parts = ref.split("#");
            Class<?> cls = Class.forName(parts[0]);
            Object o = cls.getDeclaredConstructor().newInstance();
            for (Field f : cls.getDeclaredFields()) {
                Wire w = f.getAnnotation(Wire.class);
                if (w == null) continue;
                Class<?> impl = one(classes.stream()
                    .filter(c -> f.getType().isAssignableFrom(c) && c.isAnnotationPresent(Bean.class))
                    .filter(c -> active(c.getAnnotation(Profile.class)))
                    .filter(c -> w.value().isEmpty() || w.value().equals(c.getAnnotation(Bean.class).value())));
                f.set(o, impl.getDeclaredConstructor().newInstance());
            }
            return (String)cls.getDeclaredMethod(parts[1]).invoke(o);
        } catch (InvocationTargetException e) {
            if (e.getCause() instanceof RuntimeException err) throw err;
            throw new IllegalStateException(e);
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException(e);
        }
    }
    static String lookup(String kind, String k) {
        if (kind.equals("asset") || kind.equals("setting")) return invoke(values.get(kind+":"+k));
        Method m = one(classes.stream().flatMap(c -> Arrays.stream(c.getDeclaredMethods()))
            .filter(x -> active(x.getAnnotation(Profile.class)))
            .filter(x -> kind.equals("event")
                ? x.isAnnotationPresent(Channel.class) && x.getAnnotation(Channel.class).value().equals(k)
                : x.isAnnotationPresent(Action.class) && x.getAnnotation(Action.class).value().equals(k)));
        return invoke(m.getDeclaringClass().getName()+"#"+m.getName());
    }
    public static void main(String[] args) throws Exception {
        Ops.route = Oracle::lookup;
        for (String file : Files.readAllLines(Path.of(args[0]))) classes.add(Class.forName(file));
        for (String line : Files.readAllLines(Path.of(args[1]))) {
            String[] p = line.split("\t");
            profile = p[1];
            values.clear();
            for (int i=3;i<p.length;i++) {
                String[] pair = p[i].split("=",2);
                values.put(pair[0],pair[1]);
            }
            Ops.observed = null;
            invoke(p[2]);
            System.out.println(p[0]+"\t"+Objects.requireNonNull(Ops.observed));
        }
    }
}

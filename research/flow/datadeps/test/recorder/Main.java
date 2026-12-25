import java.io.*;
import java.util.*;

/** Every line "PAIR kind writer reader name" below is a pair that the recorder must give; it must give no other pair between two methods. */
public class Main {
    static int total;
    static final int[] SQUARES = new int[5];

    static {
        for (int i = 0; i < SQUARES.length; i++) {
            if (i == 0) continue;
            SQUARES[i] = i * i;
        }
    }

    static final Object CHOSEN = new String(SQUARES.length > 3 ? "a" : "b");
    final Object chosen = new StringBuilder(SQUARES.length > 3 ? "a" : "b");        // PAIR S <clinit> <init> SQUARES

    static int square() {
        return SQUARES[3];                      // PAIR A <clinit> square ; PAIR S <clinit> square SQUARES
    }
    long wide;
    double ratio;
    private int hidden;
    int late = start();
    final int[] cells = new int[4];
    List<Object> names = new ArrayList<>();
    Map<Object, Object> index = new HashMap<>();

    Main(int hidden) {
        this.hidden = hidden;
    }

    int start() {
        return 5;
    }

    void setWide(long w, double r) {
        wide = w;
        ratio = r;
    }

    double getWide() {
        return wide * ratio;                    // PAIR F setWide getWide wide ; PAIR F setWide getWide ratio
    }

    static void addTotal(int n) {
        total = total + n;                      // the first read finds the value that nobody wrote
    }

    static int getTotal() {
        return total;                           // PAIR S addTotal getTotal total
    }

    class Inner {
        int peek() {
            return hidden;                      // PAIR F <init> peek hidden : the constructor of Main, through a method made by the compiler
        }

        void poke() {
            hidden = 9;
        }
    }

    int getHidden() {
        return hidden;                          // PAIR F poke getHidden hidden
    }

    int getLate() {
        return late;                            // PAIR F <init> getLate late : the field initializer
    }

    void fill(int[] a) {
        a[1] = 7;
        a[2] = 8;
    }

    void overwrite(int[] a) {
        a[2] = 9;
    }

    int first(int[] a) {
        return a[1];                            // PAIR A fill first
    }

    int second(int[] a) {
        return a[2];                            // PAIR A overwrite second
    }

    static int[] copy(int[] a) {
        int[] b = new int[a.length];
        System.arraycopy(a, 0, b, 0, 2);        // PAIR A fill copy
        return b;
    }

    static int ofCopy(int[] b) {
        return b[1];                            // PAIR A copy ofCopy
    }

    static int[] twin(int[] a) {
        return a.clone();                       // PAIR A fill twin ; PAIR A overwrite twin
    }

    static int ofTwin(int[] b) {
        return b[2];                            // PAIR A twin ofTwin
    }

    void addName(Object x) {
        names.add(x);
    }

    void putName(Object k, Object v) {
        index.put(k, v);
    }

    Object nameAt(int i) {
        return names.get(i);                    // PAIR C addName nameAt
    }

    Object eachName() {
        Object last = null;
        for (Object x : names) last = x;        // PAIR C addName eachName
        return last;
    }

    Object eachValue() {
        Object last = null;
        for (Map.Entry<Object, Object> e : index.entrySet()) last = e.getValue();       // PAIR C putName eachValue
        return last;
    }

    Object eachKey() {
        Object last = null;
        for (Object x : Collections.unmodifiableMap(index).keySet()) last = x;          // PAIR C putName eachKey
        return last;
    }

    List<Object> snapshot() {
        return new ArrayList<>(names);          // PAIR C addName snapshot
    }

    static Object ofSnapshot(List<Object> x) {
        return x.get(0);                        // PAIR C snapshot ofSnapshot
    }

    static void begin(StringBuilder b) {
        b.append("a").append(1);
    }

    static void forget(StringBuilder b) {
        b.setLength(0);
    }

    static void end(StringBuilder b) {
        b.append('z');
    }

    static String text(StringBuilder b) {
        return b.toString();                    // PAIR B end text : the text of begin was removed
    }

    static String joined(StringBuilder b) {
        return "x" + b;                         // PAIR B end joined
    }

    static class Fails {
        Fails() {
            throw new IllegalStateException();
        }
    }

    Runnable captured(int local) {
        return new Runnable() {
            public void run() {
                addTotal(local);                // PAIR V - run val$local
            }
        };
    }

    static class Saved implements Serializable {
        int size = 3;
        String name;
    }

    static class Rewritten {
        int a;

        Rewritten() {
            for (int i = 0; i < 3; i++) a = i > 1 ? 1 : a;
            while (a > 5) {
                a--;
            }
        }

        void again() {
            a = 2;
        }

        int get() {
            return a;                           // PAIR F again get a
        }
    }

    public static void main(String[] args) throws Exception {
        Main m = new Main(3);
        m.setWide(2, 1.5);
        m.getWide();
        square();
        addTotal(1);
        getTotal();
        Inner in = m.new Inner();
        in.peek();
        in.poke();
        m.getHidden();
        m.getLate();
        int[] a = new int[4];
        m.fill(a);
        m.overwrite(a);
        m.first(a);
        m.second(a);
        int[] c = copy(a);
        ofCopy(c);
        ofTwin(twin(a));
        Object x = new Object();
        m.addName(x);
        m.nameAt(0);
        m.eachName();
        m.putName(new Object(), new Object());
        m.eachValue();
        m.eachKey();
        ofSnapshot(m.snapshot());
        StringBuilder b = new StringBuilder();
        begin(b);
        forget(b);
        end(b);
        text(b);
        joined(b);
        try {
            new Fails();
        } catch (IllegalStateException e) {
            total = total + 0;                  // PAIR S addTotal main total
        }
        m.captured(4).run();                    // PAIR S main addTotal total
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        new ObjectOutputStream(bytes).writeObject(new Saved());
        Object o = new ObjectInputStream(new ByteArrayInputStream(bytes.toByteArray())).readObject();
        if (((Saved) o).size != 3) throw new IllegalStateException();       // written by reflection: nobody
        Rewritten r = new Rewritten();
        r.again();
        r.get();
        System.out.println("done " + ObjectStreamClass.lookup(Saved.class).getSerialVersionUID());
    }
}

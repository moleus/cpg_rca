import java.io.*;
import java.util.concurrent.*;
import java.util.function.Supplier;

final class PoolProbe51 {
    static final class Holder implements Serializable {
        final Object value;
        Holder(Object value) { this.value=value; }
    }

    static String check(Object value) throws IOException {
        try (var out=new ObjectOutputStream(OutputStream.nullOutputStream())) {
            out.writeObject(new Holder(value));
            return "ok";
        } catch (NotSerializableException error) {
            return error.getMessage();
        }
    }

    static void describe(String name,Supplier<ExecutorService> make) throws IOException {
        var pool=make.get();
        try {
            String type=pool.getClass().getName();
            String rejected=check(pool);
            if (!type.equals(rejected)) throw new IllegalStateException(name);
            System.out.println(name+","+type+","+rejected);
        } finally {
            pool.shutdownNow();
        }
    }

    public static void main(String[] args) throws IOException {
        if (!check("control").equals("ok")) throw new IllegalStateException();
        System.out.println("factory,runtime,error");
        describe("newFixedThreadPool",()->Executors.newFixedThreadPool(5));
        describe("newCachedThreadPool",Executors::newCachedThreadPool);
        describe("newSingleThreadExecutor",Executors::newSingleThreadExecutor);
        describe("newScheduledThreadPool",()->Executors.newScheduledThreadPool(1));
        describe("newSingleThreadScheduledExecutor",Executors::newSingleThreadScheduledExecutor);
    }
}

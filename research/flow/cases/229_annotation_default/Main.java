import java.lang.annotation.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info("limit " + read()); // LOG
        ping();
    }

    @Limit
    static void handler() {
    }

    static int read() {
        try {
            return Main.class.getDeclaredMethod("handler").getAnnotation(Limit.class).value();
        } catch (NoSuchMethodException e) {
            return -1;
        }
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

@Retention(RetentionPolicy.RUNTIME)
@interface Limit {
    int value() default 5; // CAUSE: default 5 -> default 6
}

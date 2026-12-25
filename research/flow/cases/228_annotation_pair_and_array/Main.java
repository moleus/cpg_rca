import java.lang.annotation.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info("tag " + read()); // LOG
        ping();
    }

    @Tags(names = {"a", "b"}) // CAUSE: "b" -> "c"
    static void handler() {
    }

    static String read() {
        try {
            return Main.class.getDeclaredMethod("handler").getAnnotation(Tags.class).names()[1];
        } catch (NoSuchMethodException e) {
            return "";
        }
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

@Retention(RetentionPolicy.RUNTIME)
@interface Tags {
    String[] names();
}

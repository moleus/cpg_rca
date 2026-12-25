import java.lang.annotation.*;
import java.lang.reflect.*;

public class Main {
    static final Logger LOG = new Logger();
    static String state = "none";

    public static void main(String[] args) throws Exception {
        Object job = new Job();
        for (Method m : job.getClass().getDeclaredMethods()) {
            if (m.isAnnotationPresent(Start.class)) {
                m.invoke(job);
            }
        }
        show();
        ping();
    }

    static void show() {
        LOG.info(state); // LOG
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

@Retention(RetentionPolicy.RUNTIME)
@interface Start {
}

class Job {
    @Start
    void begin() {
        Main.state = source();
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }
}

package guard;

public class $Gson$Preconditions {
    public static int state;

    public static void check(boolean ok) {
        state = 1; // CAUSE: = 1 -> = 2
    }
}

package util;

public class Config {
    public static int SIZE = 4; // CAUSE: = 4 -> = 5

    public static String name() {
        return "main"; // CAUSE: "main" -> "standby"
    }
}

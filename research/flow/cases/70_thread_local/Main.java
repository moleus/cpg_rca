public class Main {
    static final ThreadLocal<String> USER = new ThreadLocal<>();
    static final ThreadLocal<String> TRACE = new ThreadLocal<>();

    public static void main(String[] args) {
        authenticate();
        startTrace();
        System.out.println("acl check for " + USER.get()); // LOG
    }

    static void authenticate() {
        USER.set("hbase"); // CAUSE: "hbase" -> "anonymous"
    }

    static void startTrace() { // NOT
        TRACE.set("abc"); // EDIT: "abc" -> "def"
    }
}

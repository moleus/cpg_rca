public class Main {
    public static void main(String[] args) {
        boolean secure = isSecure();
        String scheme = secure ? secureScheme() : plainScheme();
        probe();
        System.out.println("scheme=" + scheme); // LOG
    }

    static boolean isSecure() {
        return false; // CAUSE: false -> true
    }

    static String secureScheme() {
        return "https";
    }

    static String plainScheme() {
        return "http"; // CAUSE: "http" -> "ftp"
    }

    static void probe() { // NOT
        int attempts = 1; // EDIT: = 1 -> = 2
    }
}

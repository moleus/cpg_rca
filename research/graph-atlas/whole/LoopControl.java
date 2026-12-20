final class LoopControl {
    static int submitted;
    static String observed;
    static int source() { return submitted; }
    static void error(int input) { observed+="."+input; }

    static void skip(int n) {
        int value=source();
        while (n-->0) value=0;
        error(value);
    }

    static void carry(int n) {
        int value=0;
        while (n-->0) {
            error(value);
            value=source();
        }
    }

    static void empty(int n) {
        int value=source();
        for (int item:new int[n]) value=item;
        error(value);
    }

    static void previous(int n) {
        int value=0;
        value=source();
        for (;n>0;) {
            n--;
            value=0;
        }
        error(value);
    }

    static void overwritten(int n) {
        int value=source();
        while (n-->0) value=0;
        value=7;
        error(value);
    }

    static void mandatory(int n) {
        int value=source();
        do { value=0; } while (--n>0);
        error(value);
    }

    static void different(int n) {
        int value=1;
        int other=source();
        while (n-->0) other=0;
        error(value);
    }

    static void blocked(int n) {
        int value=source();
        while (n>=0) {
            value=7;
            n--;
        }
        error(value);
    }

    public static void main(String[] args) {
        for (String name:new String[]{"skip","carry","empty","previous","overwritten","mandatory","different","blocked"}) {
            for (int n=0;n<=2;n++) for (int input:new int[]{9,11}) {
                submitted=input;
                observed="";
                switch (name) {
                    case "skip" -> skip(n);
                    case "carry" -> carry(n);
                    case "empty" -> empty(n);
                    case "previous" -> previous(n);
                    case "overwritten" -> overwritten(n);
                    case "mandatory" -> mandatory(n);
                    case "different" -> different(n);
                    case "blocked" -> blocked(n);
                }
                System.out.println(name+","+n+","+input+","+observed);
            }
        }
    }
}

package toys;

// The driver lives outside the CPG so that all subject methods keep their real roots.
public class Toys {
    static void leaf() {
        System.err.println("X");
    }
    static void adjacent() {
        leaf();
        leaf();
        System.err.println("D");
    }
    static void separated() {
        System.err.println("A");
        leaf();
        System.err.println("B");
        leaf();
        System.err.println("D");
    }
    static void join(boolean left) {
        if (left) {
            System.err.println("L");
            leaf();
            System.err.println("P");
        } else {
            System.err.println("R");
            leaf();
            System.err.println("Q");
        }
        leaf();
        System.err.println("D");
    }
    static void maybe(boolean skip) {
        if (skip) {
            return;
        }
        System.err.println("M");
    }
    static void empty(boolean x, boolean y) {
        maybe(x);
        maybe(y);
    }
    static void twins(boolean left) {
        if (left) {
            System.err.println("T");
        } else {
            System.err.println("T");
        }
        leaf();
    }
    static int value() {
        System.err.println("V");
        return 1;
    }
    static int tail() {
        return value();
    }
    static void loop(int n) {
        System.err.println("H");
        while (n > 0) {
            leaf();
            System.err.println("T");
            n--;
        }
        leaf();
        System.err.println("D");
    }
    static void descend(int n) {
        if (n <= 0) {
            System.err.println("Z");
            return;
        }
        System.err.println("U");
        descend(n - 1);
        System.err.println("V");
    }
    static void recurse(int n) {
        descend(n);
        System.err.println("D");
    }
    static void ping(int n) {
        if (n > 0) {
            System.err.println("P");
            pong(n - 1);
            System.err.println("Q");
        }
    }
    static void pong(int n) {
        if (n > 0) {
            System.err.println("R");
            ping(n - 1);
            System.err.println("S");
        }
    }
    static void mutual(int n) {
        ping(n);
        System.err.println("D");
    }
    static void hidden(int n) {
        if (n > 0) {
            hidden(n - 1);
            System.err.println("W");
        }
    }
    static void silentPush(int n) {
        hidden(n);
        System.err.println("D");
    }
    // Two deliberate limits of the abstraction. Keep them outside the main grid.
    static void correlated(boolean b) {
        if (b) {
            leaf();
        }
        if (b) {
            System.err.println("Y");
        }
    }
    static int combined() {
        return value() + value();
    }
    // Six independent bits select one of two call sites per layer.
    static void tree(int x) {
        if ((x & 1) == 0) {
            System.err.println("A");
            layer1(x);
            System.err.println("B");
        } else {
            System.err.println("C");
            layer1(x);
            System.err.println("D");
        }
    }
    static void layer1(int x) {
        if ((x & 2) == 0) {
            System.err.println("E");
            layer2(x);
            System.err.println("F");
        } else {
            System.err.println("G");
            layer2(x);
            System.err.println("H");
        }
    }
    static void layer2(int x) {
        if ((x & 4) == 0) {
            System.err.println("I");
            layer3(x);
            System.err.println("J");
        } else {
            System.err.println("K");
            layer3(x);
            System.err.println("L");
        }
    }
    static void layer3(int x) {
        if ((x & 8) == 0) {
            System.err.println("M");
            layer4(x);
            System.err.println("N");
        } else {
            System.err.println("O");
            layer4(x);
            System.err.println("P");
        }
    }
    static void layer4(int x) {
        if ((x & 16) == 0) {
            System.err.println("Q");
            layer5(x);
            System.err.println("R");
        } else {
            System.err.println("S");
            layer5(x);
            System.err.println("T");
        }
    }
    static void layer5(int x) {
        if ((x & 32) == 0) {
            System.err.println("U");
            layer6(x);
            System.err.println("V");
        } else {
            System.err.println("W");
            layer6(x);
            System.err.println("X");
        }
    }
    static void layer6(int x) {
        System.err.println("Z");
    }
}

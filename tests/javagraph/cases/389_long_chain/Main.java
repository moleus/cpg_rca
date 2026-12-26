public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(s1()); // LOG
        ping();
    }

    static String s1() {
        return s2();
    }

    static String s2() {
        return s3();
    }

    static String s3() {
        return s4();
    }

    static String s4() {
        return s5();
    }

    static String s5() {
        return s6();
    }

    static String s6() {
        return s7();
    }

    static String s7() {
        return s8();
    }

    static String s8() {
        return s9();
    }

    static String s9() {
        return s10();
    }

    static String s10() {
        return s11();
    }

    static String s11() {
        return s12();
    }

    static String s12() {
        return s13();
    }

    static String s13() {
        return s14();
    }

    static String s14() {
        return s15();
    }

    static String s15() {
        return s16();
    }

    static String s16() {
        return s17();
    }

    static String s17() {
        return s18();
    }

    static String s18() {
        return s19();
    }

    static String s19() {
        return s20();
    }

    static String s20() {
        return s21();
    }

    static String s21() {
        return s22();
    }

    static String s22() {
        return s23();
    }

    static String s23() {
        return s24();
    }

    static String s24() {
        return s25();
    }

    static String s25() {
        return s26();
    }

    static String s26() {
        return s27();
    }

    static String s27() {
        return s28();
    }

    static String s28() {
        return s29();
    }

    static String s29() {
        return s30();
    }

    static String s30() {
        return s31();
    }

    static String s31() {
        return s32();
    }

    static String s32() {
        return s33();
    }

    static String s33() {
        return s34();
    }

    static String s34() {
        return s35();
    }

    static String s35() {
        return s36();
    }

    static String s36() {
        return s37();
    }

    static String s37() {
        return s38();
    }

    static String s38() {
        return s39();
    }

    static String s39() {
        return s40();
    }

    static String s40() {
        return s41();
    }

    static String s41() {
        return s42();
    }

    static String s42() {
        return s43();
    }

    static String s43() {
        return s44();
    }

    static String s44() {
        return s45();
    }

    static String s45() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

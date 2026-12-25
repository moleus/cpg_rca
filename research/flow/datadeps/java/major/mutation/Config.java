package major.mutation;

import java.util.BitSet;

/** Replaces the class of Major: the number of the active mutant comes from a system property, 0 records which mutants the test covers. */
public final class Config {
    public static int __M_NO = Integer.getInteger("mutant", -1);
    public static final BitSet COVERED = new BitSet();

    public static boolean COVERED(int from, int to) {
        synchronized (COVERED) {
            COVERED.set(from, to + 1);
        }
        return false;
    }
}

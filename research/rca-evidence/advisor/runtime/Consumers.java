import java.io.EOFException;
import java.io.IOException;
import probe.Tap;

/** Run the surrounding methods after fixing the primary grids. These are separate checks. */
final class Consumers {
    interface Call { int execute(int mode) throws IOException; }

    static void attempt(String issue, String label, Call call) throws IOException {
        String[] outcome = new String[5];
        for (int mode = 0; mode < 5; mode++) {
            Tap.reset(mode == 2);
            int fault = 0;
            try {
                outcome[mode] = Integer.toString(call.execute(mode));
            } catch (ArrayIndexOutOfBoundsException | IllegalArgumentException | EOFException e) {
                outcome[mode] = e.getClass().getSimpleName();
                StackTraceElement origin = e.getStackTrace()[0];
                if (!origin.getClassName().startsWith("java.")) fault = origin.getLineNumber();
            }
            System.out.printf("consumers,%s,%s,%s,%s,%d,%d,%d,%d,%d,%d,%d,%s%n",
                    issue, label, Matrix.MODES[mode], outcome[mode], fault, Matrix.bit(Tap.hit),
                    Tap.changed, Tap.updates, Tap.bulkCalls, Tap.bulkBytes, Tap.event, Tap.calls);
        }
        Matrix.require(outcome[0].equals(outcome[1]) && outcome[3].equals(outcome[4]), "Consumer observer");
    }

    static void run() throws IOException {
        Tap.trace = true;
        System.out.println("consumers,issue,example,mode,result,fault_line,signal,changed,updates,bulk_calls,bulk_bytes,event_line,method_entries");
        for (int n : new int[]{32767, 32768}) {
            attempt(Matrix.HBASE, "qualifier_" + n, mode -> switch (mode) {
                case 0 -> oldraw.Host.midpoint(n);
                case 1, 2 -> oldtap.Host.midpoint(n);
                case 3 -> newtap.Host.midpoint(n);
                default -> newraw.Host.midpoint(n);
            });
        }
        for (int words : new int[]{1, 128}) {
            attempt(Matrix.CASSANDRA, "deserialize_" + words, mode -> switch (mode) {
                case 0 -> oldraw.Host.deserialize(words);
                case 1, 2 -> oldtap.Host.deserialize(words);
                case 3 -> newtap.Host.deserialize(words);
                default -> newraw.Host.deserialize(words);
            });
        }
        for (int kind : new int[]{0, 1}) {
            attempt(Matrix.CASSANDRA, kind == 0 ? "available" : "unsigned_byte", mode -> switch (mode) {
                case 0 -> oldraw.Host.consumer(kind);
                case 1, 2 -> oldtap.Host.consumer(kind);
                case 3 -> newtap.Host.consumer(kind);
                default -> newraw.Host.consumer(kind);
            });
        }
        for (String attr : new String[]{null, "\u1000"}) {
            attempt(Matrix.NIFI, attr == null ? "missing" : "present", mode -> switch (mode) {
                case 0 -> oldraw.Host.partition(attr, 8);
                case 1, 2 -> oldtap.Host.partition(attr, 8);
                case 3 -> newtap.Host.partition(attr, 8);
                default -> newraw.Host.partition(attr, 8);
            });
        }
        for (String text : new String[]{"zbc", "\uff5abc", "\uff5a..b"}) {
            String tag = text.charAt(0) == 'z' ? "ascii" : text.length() == 3 ? "unicode" : "also_dots";
            attempt(Matrix.OZONE, tag, mode -> {
                switch (mode) {
                    case 0 -> oldraw.HddsClientUtils.verifyResourceName(text, true);
                    case 1, 2 -> oldtap.HddsClientUtils.verifyResourceName(text, true);
                    case 3 -> newtap.HddsClientUtils.verifyResourceName(text, true);
                    default -> newraw.HddsClientUtils.verifyResourceName(text, true);
                }
                return 1;
            });
        }
    }
}

import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.Map;
import probe.Tap;

/** Fixed synthetic inputs only. No driver starts any service or calls the projects' build tools. */
public final class Matrix {
    static final String HBASE = "HBASE-13329";
    static final String CASSANDRA = "CASSANDRA-2165";
    static final String OZONE = "HDDS-8920";
    static final String NIFI = "NIFI-9727";
    static final String[] MODES = {"parent", "observe", "intervene", "fix_observe", "fix"};
    static final Map<String, Counts> grid = new LinkedHashMap<>();
    static final Map<String, Seen> samples = new LinkedHashMap<>();

    static int bit(boolean b) { return b ? 1 : 0; }

    record Result(String label, int value, boolean ok, int available, int fault, byte[] detail) {
        boolean same(Result other) {
            return label.equals(other.label) && value == other.value && ok == other.ok
                    && fault == other.fault && Arrays.equals(detail, other.detail);
        }
    }

    interface Trial {
        Result execute(int mode) throws IOException;
    }

    record Seen(Result r, String lines, int visits, boolean signal, int raw) {}

    static class Counts {
        int n, parentFails, flags, flaggedFails, interventionFails, fixedFails, fixedFlags, recovered,
                damaged, sameAsFix, sameAsFixWithAvailable, repaired, unchangedControls;
        final int[][] coverage = new int[512][2];

        void pre(Result r) {
            n++;
            parentFails += bit(!r.ok);
            flags += bit(Tap.hit);
            flaggedFails += bit(Tap.hit && !r.ok);
            for (int line = Tap.lines.nextSetBit(0); line >= 0; line = Tap.lines.nextSetBit(line + 1)) {
                coverage[line][bit(r.ok)]++;
            }
        }

        void post(Result pre, Result action, Result fix, boolean changed) {
            interventionFails += bit(!action.ok);
            fixedFails += bit(!fix.ok);
            fixedFlags += bit(Tap.hit);
            recovered += bit(!pre.ok && fix.ok);
            damaged += bit(pre.ok && !fix.ok);
            sameAsFix += bit(action.same(fix));
            sameAsFixWithAvailable += bit(action.same(fix) && action.available == fix.available);
            repaired += bit(changed && !pre.ok && action.ok);
            unchangedControls += bit(pre.ok && pre.same(action));
        }

        void show(String group) {
            String[] parts = group.split(",");
            System.out.printf("matrix,%s,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d%n",
                group, n, parentFails, flags, flaggedFails, interventionFails, fixedFails, fixedFlags,
                recovered, damaged, sameAsFix, sameAsFixWithAvailable, repaired, unchangedControls);
            if (!parts[1].equals("all")) return;
            for (int line = 0; line < coverage.length; line++) {
                int[] cells = coverage[line];
                if (cells[0] + cells[1] > 0) {
                    System.out.printf("lines,%s,%d,%d,%d,%d,%d%n", parts[0], line,
                            cells[0], cells[1], parentFails, n - parentFails);
                }
            }
        }
    }

    static void require(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    static Result call(Trial t, int mode, String issue, String label) throws IOException {
        Tap.reset(mode == 2);
        Result r = t.execute(mode);
        boolean observed = mode > 0 && mode < 4;
        if (!observed || mode != 2) require(Tap.changed == 0, "Passive probe changed result");
        if (!observed) require(Tap.visits == 0, "Raw path instrumented");
        if (!label.isEmpty()) {
            String lines = Tap.executed();
            if (mode == 1) samples.put(issue + "/" + label,
                    new Seen(r, lines, Tap.visits, Tap.hit, Tap.raw));
            System.out.printf("examples,%s,%s,%s,%s,%d,%d,%d,%d,%s,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%s%n",
                    issue, label, MODES[mode], r.label, r.value, bit(r.ok), r.available, r.fault,
                    Tap.path, Tap.context, Tap.event, Tap.x, Tap.y, Tap.raw, Tap.updates,
                    bit(Tap.hit), Tap.changed, Tap.visits, Tap.lines.cardinality(), lines);
        }
        return r;
    }

    static void run(String issue, String group, String label, Trial t) throws IOException {
        Counts total = null, part = null;
        if (!group.isEmpty()) {
            total = grid.computeIfAbsent(issue + ",all", k -> new Counts());
            part = grid.computeIfAbsent(issue + "," + group, k -> new Counts());
        }
        Result pre = call(t, 0, issue, label);
        Result seen = call(t, 1, issue, label);
        require(pre.same(seen) && pre.available == seen.available, "Parent observer");
        boolean fired = Tap.hit;
        if (total != null) {
            Ambiguity.add(issue, seen.value, seen.ok);
            total.pre(seen);
            part.pre(seen);
        }
        Result action = call(t, 2, issue, label);
        boolean changed = Tap.changed > 0;
        require(changed == fired, "Intervention did not match observed precondition");
        if (!changed) require(action.same(pre) && action.available == pre.available, "Spurious change");
        Result fresh = call(t, 3, issue, label);
        if (total != null) {
            total.post(pre, action, fresh, changed);
            part.post(pre, action, fresh, changed);
        }
        Result post = call(t, 4, issue, label);
        require(post.same(fresh) && post.available == fresh.available, "Fix observer");
    }

    static void hbase(int prefix, int offset, int kind, boolean malformed, String label)
            throws IOException {
        // kind 0 and 1 differ at the same position; kind 2 is a proper prefix.
        int na = prefix + (kind == 2 ? 0 : 1);
        int nb = prefix + 1;
        int other = offset == 0 ? 0 : offset + 3;
        byte[] left = new byte[malformed ? prefix - 1 : offset + na];
        byte[] right = new byte[other + nb];
        right[other + prefix] = (byte) (kind == 0 ? 2 : 1);
        // Keep declared lengths equal in the boundary pair. An extra byte after
        // the first mismatch changes neither the ordering nor the common prefix.
        if (label.equals("same_length_safe")) {
            na++;
            nb++;
            left = Arrays.copyOf(left, offset + na);
            right = Arrays.copyOf(right, other + nb);
        }
        final byte[] a = left, b = right;
        final int n = na, m = nb;
        if (!malformed) require(Arrays.compareUnsigned(a, offset, offset+n, b, other, other+m) < 0,
                "Invalid ordering");
        String bin = prefix < 32768 ? "below" : "at_or_above";
        run(HBASE, malformed || !label.isEmpty() ? "" : bin, label, mode -> {
            try {
                byte[] mid = switch (mode) {
                    case 0 -> oldraw.HFileWriterImpl.probe(a, offset, n, b, other, m);
                    case 1, 2 -> oldtap.HFileWriterImpl.probe(a, offset, n, b, other, m);
                    case 3 -> newtap.HFileWriterImpl.probe(a, offset, n, b, other, m);
                    default -> newraw.HFileWriterImpl.probe(a, offset, n, b, other, m);
                };
                boolean good = !malformed
                    && Arrays.compareUnsigned(a, offset, offset+n, mid, 0, mid.length) < 0
                    && Arrays.compareUnsigned(mid, 0, mid.length, b, other, other+m) <= 0;
                return new Result("array_length", mid.length, good, -1, 0, mid);
            } catch (ArrayIndexOutOfBoundsException error) {
                StackTraceElement top = error.getStackTrace()[0];
                require(top.getMethodName().equals("getMinimumMidpointArray"), "Different origin");
                return new Result("array_bounds", -1, false, -1, top.getLineNumber(), null);
            }
        });
    }

    static void bytes(int octet, int offset, String label) throws IOException {
        byte[] data = new byte[offset + 2];
        data[offset] = (byte) octet;
        int count = octet < 0 ? 0 : 1;
        int expected = new ByteArrayInputStream(data, offset, count).read();
        String bin = count == 0 ? "empty" : octet < 128 ? "low" : octet == 255 ? "ff" : "high";
        run(CASSANDRA, label.isEmpty() ? bin : "", label, mode -> {
            ByteBuffer input = ByteBuffer.wrap(data, offset, count);
            InputStream stream = switch (mode) {
                case 0 -> oldraw.ByteBufferUtil.inputStream(input);
                case 1, 2 -> oldtap.ByteBufferUtil.inputStream(input);
                case 3 -> newtap.ByteBufferUtil.inputStream(input);
                default -> newraw.ByteBufferUtil.inputStream(input);
            };
            int available = stream.available();
            int actual = stream.read();
            require(input.position() == offset, "Input buffer modified");
            return new Result("read", actual, actual == expected, available, 0, null);
        });
    }

    static void character(char c, boolean strict, String label) throws IOException {
        boolean expected = "abcdefghijklmnopqrstuvwxyz0123456789.-".indexOf(c) >= 0
                || (!strict && c == '_');
        boolean name = !label.isEmpty();
        String bin = (strict ? "strict_" : "loose_") + (c < 128 ? "ascii" : "non_ascii");
        run(OZONE, name ? "" : bin, label, mode -> {
            boolean actual;
            if (name) {
                // All sample characters are legal in first position if admitted by the alphabet.
                String text = c + "bc";
                try {
                    switch (mode) {
                        case 0 -> oldraw.HddsClientUtils.verifyResourceName(text, strict);
                        case 1, 2 -> oldtap.HddsClientUtils.verifyResourceName(text, strict);
                        case 3 -> newtap.HddsClientUtils.verifyResourceName(text, strict);
                        default -> newraw.HddsClientUtils.verifyResourceName(text, strict);
                    }
                    actual = true;
                } catch (IllegalArgumentException ex) {
                    actual = false;
                }
            } else {
                actual = switch (mode) {
                    case 0 -> oldraw.HddsClientUtils.probe(c, strict);
                    case 1, 2 -> oldtap.HddsClientUtils.probe(c, strict);
                    case 3 -> newtap.HddsClientUtils.probe(c, strict);
                    default -> newraw.HddsClientUtils.probe(c, strict);
                };
            }
            return new Result("accepted", bit(actual), actual == expected, -1, 0, null);
        });
    }

    static void partition(int hash, int n, String bin, String label) throws IOException {
        byte[] slots = new byte[n];
        run(NIFI, bin, label, mode -> {
            int idx = switch (mode) {
                case 0 -> oldraw.CorrelationAttributePartitioner.probe(hash, n);
                case 1, 2 -> oldtap.CorrelationAttributePartitioner.probe(hash, n);
                case 3 -> newtap.CorrelationAttributePartitioner.probe(hash, n);
                default -> newraw.CorrelationAttributePartitioner.probe(hash, n);
            };
            boolean good = idx >= 0 && idx < n;
            if (!label.isEmpty()) {
                // Small stand-in for the actual caller's array subscript (line 53).
                try {
                    require(slots[idx] == 0 && good, "Array control");
                } catch (ArrayIndexOutOfBoundsException bad) {
                    require(!good, "Array oracle");
                }
            }
            return new Result(good ? "partition" : "array_bounds", idx, good, -1, 0, null);
        });
    }

    static void pair(String issue, String first, String second, String boundary) {
        Seen a = samples.get(issue + "/" + first);
        Seen b = samples.get(issue + "/" + second);
        boolean same = boundary.equals("raw_index") ? a.raw == b.raw : a.r.value == b.r.value
                && a.r.label.equals(b.r.label) && a.r.fault == b.r.fault;
        require(same && a.signal != b.signal, "Expected matched boundary");
        System.out.printf("pairs,%s,%s,%s,%s,%d,%d,%d,%d,%d%n", issue, first, second, boundary,
                bit(same), bit(a.lines.equals(b.lines)), bit(a.visits == b.visits),
                bit(a.signal), bit(b.signal));
    }

    public static void main(String[] args) throws IOException {
        System.out.println("ambiguity,issue,view,failed,passed,groups,mixed,min_errors,same_pairs,total_pairs");
        System.out.println("examples,issue,example,mode,outcome,value,ok,available,fault_line,path,context_line,event_line,x,y,raw,updates,signal,changed,visits,distinct_lines,lines");
        System.out.println("matrix,issue,bin,n,fail_before,signal,signal_in_fail,fail_intervention,fail_after,signal_after,recovered,regressed,intervention_same_primary,intervention_same_with_available,intervention_recovered,intervention_same_controls");
        System.out.println("pairs,issue,left,right,boundary,same_boundary,same_lines,same_visit_count,left_signal,right_signal");
        System.out.println("lines,issue,line,fail_executed,pass_executed,fail_total,pass_total");
        for (int prefix : new int[]{0, 1, 31, 1024, 32765, 32766, 32767, 32768, 32769, 33000})
            for (int offset : new int[]{0, 3, 127})
                for (int kind = 0; kind < 3; kind++) hbase(prefix, offset, kind, false, "");
        hbase(32767, 0, 0, false, "same_length_safe");
        hbase(32768, 0, 0, false, "overflow");
        hbase(32768, 0, 0, true, "invalid_length");
        for (int offset : new int[]{0, 7}) for (int i = -1; i < 256; i++) bytes(i, offset, "");
        bytes(-1, 0, "empty");
        bytes(0, 0, "zero");
        bytes(127, 0, "seven_bits");
        bytes(128, 0, "eight_bits");
        bytes(255, 0, "ff");
        for (boolean strict : new boolean[]{true, false})
            for (int i = 0; i <= 65535; i++) character((char) i, strict, "");
        character('z', true, "ascii_z");
        character((char) 0xff5a, true, "fullwidth_z");
        character('3', true, "ascii_3");
        character((char) 0x0663, true, "arabic_3");
        character('_', true, "underscore_strict");
        character('_', false, "underscore_loose");
        character('Z', true, "uppercase");
        for (int h = 0; h <= 65535; h++)
            for (int n : new int[]{1, 8, 257}) partition(h, n, "hash16", "");
        // Deliberately separate engineered controls from the complete small-input grid.
        for (int n : new int[]{93, 94, 128, 256}) partition(3819455, n, "selected", "");
        partition(0, 8, "", "negative");
        partition(4096, 8, "", "too_large");
        partition(3819455, 93, "", "limit_93");
        partition(3819455, 94, "", "limit_94");
        pair(HBASE, "overflow", "invalid_length", "exception_and_line");
        pair(CASSANDRA, "ff", "empty", "read");
        pair(OZONE, "fullwidth_z", "ascii_z", "accepted");
        pair(OZONE, "arabic_3", "ascii_3", "accepted");
        pair(NIFI, "limit_93", "limit_94", "raw_index");
        grid.forEach((name, counts) -> counts.show(name));
        Ambiguity.flush();
        Consumers.run();
    }
}

// Outside the analyzed sources. Run only on the two original controls.
class Witness {
    public static void main(String[] args) {
        int[] signals = {0};
        Probe.update(new Observer() {
            void signal() { signals[0]++; }
        });
        if (Probe.ticks != 1 || Probe.counters[0] != 7 || signals[0] != Integer.parseInt(args[0]))
            throw new AssertionError("unexpected control behavior");
    }
}

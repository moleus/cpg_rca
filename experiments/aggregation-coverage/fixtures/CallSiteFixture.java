package org.opensearch.search.aggregations.fixture;

interface WideCall {
    long wide(long integer, double fraction);
}

class FixtureBase {
    final int seed;

    FixtureBase(int seed) {
        this.seed = seed;
    }

    int parentValue() {
        return seed;
    }
}

/** Exercises stack shapes and invocation opcodes used by the probe. */
public final class CallSiteFixture extends FixtureBase implements WideCall {
    private static volatile int sink;

    CallSiteFixture(int seed) {
        // The helper call executes while uninitializedThis is on the stack.
        super(identity(seed));
    }

    private static int identity(int value) {
        return value;
    }

    @Override
    public long wide(long integer, double fraction) {
        return integer + (long) fraction + seed;
    }

    private int special() {
        return super.parentValue();
    }

    private static int recurse(int depth) {
        return depth == 0 ? 0 : 1 + recurse(depth - 1);
    }

    private static void throwFailure() {
        throw new IllegalStateException("expected fixture failure");
    }

    private static void leaf() {
        // The call site is counted. This method has no call sites.
    }

    private static void worker(int count) {
        for (int i = 0; i < count; i++) {
            leaf();
        }
    }

    public static void parallel() throws InterruptedException {
        Thread[] threads = new Thread[4];
        for (int i = 0; i < threads.length; i++) {
            threads[i] = new Thread(() -> worker(1000));
            threads[i].start();
        }
        for (Thread thread : threads) {
            thread.join();
        }
    }

    public static String exercise() {
        CallSiteFixture value = new CallSiteFixture(7);
        WideCall throughInterface = value;
        long result = throughInterface.wide(4L, 2.5) + value.wide(3L, 1.5);
        result += value.special();
        result += identity(1) + identity(2);
        result += recurse(3);
        Runnable task = () -> sink++;
        task.run();
        try {
            throwFailure();
        } catch (IllegalStateException expected) {
            result += 5;
        }
        return "value=" + result;
    }

    public static void main(String[] args) throws Exception {
        // Keep the command loop outside the probe scope. Replies mark a quiet snapshot window.
        fixturecontrol.FixtureDriver.main(args);
    }
}

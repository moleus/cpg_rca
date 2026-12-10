package fixturecontrol;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;
import org.opensearch.search.aggregations.fixture.CallSiteFixture;
import org.opensearch.search.aggregations.fixture.NoDebugFixture;
import org.opensearch.search.aggregationsSibling.OutsideFixture;

/** Sends replies after all measured fixture work has stopped. */
public final class FixtureDriver {
    public static void main(String[] args) throws Exception {
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        System.out.println("READY");
        String command;
        while ((command = in.readLine()) != null) {
            if (command.equals("run")) {
                System.out.println(CallSiteFixture.exercise());
            } else if (command.equals("parallel")) {
                CallSiteFixture.parallel();
                System.out.println("PARALLEL");
            } else if (command.equals("isolate")) {
                URL url = Path.of(args[0]).toUri().toURL();
                try (URLClassLoader child = new URLClassLoader(new URL[] {url}, null)) {
                    Object result = child.loadClass("org.opensearch.search.aggregations.fixture.IsolatedFixture")
                        .getMethod("run").invoke(null);
                    System.out.println(result);
                }
            } else if (command.equals("outside")) {
                System.out.println(OutsideFixture.run());
            } else if (command.equals("nodebug")) {
                System.out.println(NoDebugFixture.run());
            } else if (command.equals("quit")) {
                return;
            } else {
                throw new IllegalArgumentException(command);
            }
        }
    }
}

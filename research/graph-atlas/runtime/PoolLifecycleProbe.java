import java.util.HashMap;
import java.util.Map;

public final class PoolLifecycleProbe {
    record Client(int id) {}
    record Wrapper(Client client) {}

    static final class Resource {
        boolean open = true;
        void close() {
            if (!open) throw new AssertionError("closed twice");
            open = false;
        }
    }

    static final class Factory {
        final Map<Client, Resource> resources = new HashMap<>();

        void release(Wrapper wrapper, boolean unwrap) {
            Object key = unwrap ? wrapper.client() : wrapper;
            if (resources.containsKey(key)) {
                resources.get(key).close();
                resources.remove(key);
            }
        }
    }

    static void run(String scenario, boolean unwrap) {
        Factory factory = new Factory();
        Client client = new Client(1);
        Resource first = null;
        if (!scenario.equals("cold") && !scenario.equals("refused")) {
            first = new Resource();
            factory.resources.put(client, first);
            Factory owner = scenario.equals("other_factory") ? new Factory() : factory;
            Client released = scenario.equals("other_client") ? new Client(2) : client;
            if (!scenario.equals("skipped")) owner.release(new Wrapper(released), unwrap);
        }
        int retained = factory.resources.size();
        int open = first != null && first.open ? 1 : 0;
        int capacity = scenario.equals("spare") ? 2 : 1;
        String next = scenario.equals("refused") ? "REFUSED" : open >= capacity ? "FULL" : "OK";
        boolean cleaned = unwrap && (scenario.equals("same") || scenario.equals("spare"));
        int expectedOpen = switch (scenario) {
            case "cold", "refused" -> 0;
            case "same", "spare" -> cleaned ? 0 : 1;
            case "other_factory", "other_client", "skipped" -> 1;
            default -> throw new AssertionError(scenario);
        };
        String expectedNext = switch (scenario) {
            case "refused" -> "REFUSED";
            case "cold", "spare" -> "OK";
            case "same" -> unwrap ? "OK" : "FULL";
            default -> "FULL";
        };
        if (open != expectedOpen || retained != expectedOpen || !next.equals(expectedNext))
            throw new AssertionError(scenario + " " + unwrap);
        System.out.printf("%s,%s,%d,%d,%d,%s%n", scenario, unwrap ? "client" : "wrapper",
                capacity, retained, open, next);
    }

    public static void main(String[] args) {
        System.out.println("scenario,key,capacity,retained,open,next");
        for (String scenario : new String[]{"cold", "same", "spare", "refused",
                "other_factory", "other_client", "skipped"}) {
            run(scenario, false);
            run(scenario, true);
        }
    }
}

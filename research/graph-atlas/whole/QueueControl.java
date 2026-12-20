import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.LinkedBlockingQueue;

public class QueueControl {
    record Task(Map<Integer,Integer> definitions) {}
    record Outcome(int keys, int initialized, String start, String end) {}

    static Map<Integer,Integer> produce(boolean fixed, int projectId, int buildDefinitionId) {
        if (!fixed) return new HashMap<Integer,Integer>(projectId, buildDefinitionId);
        Map<Integer,Integer> definitions = new HashMap<>();
        definitions.put(projectId, buildDefinitionId);
        return definitions;
    }

    static String read(Map<String,Integer> context) {
        return context.containsKey("projectScmRoot") ? "found" : "missing";
    }

    static Outcome consume(Task task, boolean matches) {
        Map<String,Integer> context = new HashMap<>();
        int count = 0;
        String start = "skipped";
        String end;
        try {
            for (int projectId : task.definitions().keySet()) {
                count++;
                context = new HashMap<>();
                if (matches) context.put("projectScmRoot", projectId);
                start = read(context);
                if (start.equals("missing")) break;
            }
        } finally {
            end = read(context);
        }
        return new Outcome(task.definitions().size(), count, start, end);
    }

    public static void main(String[] args) throws Exception {
        System.out.println("revision,project,definition,root_matches,keys,initialized,start_read,end_read");
        for (boolean fix : new boolean[]{false,true}) {
            for (int project : new int[]{1,17}) {
                for (int definition : new int[]{1,5}) {
                    for (int matches : new int[]{0,1}) {
                        var queue = new LinkedBlockingQueue<Task>();
                        var result = new java.util.concurrent.FutureTask<Outcome>(
                            () -> consume(queue.take(), matches == 1));
                        var task = new Task(produce(fix, project, definition));
                        Thread.startVirtualThread(result);
                        queue.put(task);
                        var actual = result.get();
                        var expected = !fix ? new Outcome(0,0,"skipped","missing")
                            : matches == 0 ? new Outcome(1,1,"missing","missing")
                            : new Outcome(1,1,"found","found");
                        if (!actual.equals(expected)) throw new AssertionError(actual);
                        System.out.printf("%s,%d,%d,%d,%d,%d,%s,%s%n", fix ? "fix" : "parent", project,
                            definition, matches, actual.keys(), actual.initialized(), actual.start(), actual.end());
                    }
                }
            }
        }
    }
}

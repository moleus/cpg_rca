import java.io.*;
import java.util.*;
import java.util.stream.Collectors;
import org.apache.felix.configurator.impl.model.*;

public class ObserveStream extends ObjectOutputStream {
    private final Object argument;

    ObserveStream(OutputStream target, Object argument) throws IOException {
        super(target);
        this.argument = argument;
        enableReplaceObject(true);
    }

    protected Object replaceObject(Object value) {
        if (value instanceof Dictionary) {
            String path = StackWalker.getInstance().walk(s -> s
                .filter(f -> f.getClassName().startsWith("org.apache.felix.") && f.getMethodName().equals("writeObject"))
                .map(f -> f.getClassName().substring(f.getClassName().lastIndexOf('.') + 1) + "." + f.getMethodName())
                .collect(Collectors.joining("/")));
            System.out.println(value.getClass().getName() + " " + (argument == value) + " " + path);
        }
        return value;
    }

    @SuppressWarnings("unchecked")
    public static void main(String[] args) throws Exception {
        Hashtable<String,Object> input = (Hashtable<String,Object>) Class.forName(args[0]).getConstructor().newInstance();
        input.put("key", "original");
        State state = new State();
        state.add(new Config("example", input, 1, 0, ConfigPolicy.DEFAULT));
        try (ObserveStream out = new ObserveStream(new FileOutputStream(args[1]), input)) {
            out.writeObject(state);
        }
        Config restored = State.createOrReadState(new File(args[1])).getConfigurations("example").iterator().next();
        if (!"original".equals(restored.getProperties().get("key"))) throw new AssertionError();
    }
}

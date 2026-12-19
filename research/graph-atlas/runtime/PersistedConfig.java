import java.io.*;
import java.util.*;
import org.apache.felix.configurator.impl.model.*;

public class PersistedConfig {
    @SuppressWarnings("unchecked")
    public static void main(String[] args) throws Exception {
        File file = new File(args[1]);
        if (args[0].equals("read")) {
            try {
                State state = State.createOrReadState(file);
                Config config = state.getConfigurations("example").iterator().next();
                System.out.println(config.getProperties().getClass().getName() + " " + config.getProperties().get("key"));
            } catch (IOException | ClassNotFoundException ex) {
                System.out.println(ex.getClass().getName() + " " + ex.getMessage().replace(' ', '_'));
            }
            return;
        }
        Hashtable<String,Object> input = (Hashtable<String,Object>) Class.forName(args[2]).getConstructor().newInstance();
        input.put("key", "original");
        Config config = new Config("example", input, 1, 0, ConfigPolicy.DEFAULT);
        State state = new State();
        state.add(config);
        if (args[0].equals("mutate")) input.put("key", "changed");
        State.writeState(file, state);
        System.out.println(config.getProperties().getClass().getName() + " " + (config.getProperties() == input));
    }
}

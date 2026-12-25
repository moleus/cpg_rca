import java.util.concurrent.Callable;
import java.util.concurrent.Executors;

public class Main {
    public static void main(String[] args) throws Exception {
        Callable<Shard> task = Shard::new;
        String text = Executors.callable(() -> { }, task.call()).call().toString();
        System.out.println(text); // LOG
    }
}

class Shard {
    @Override
    public String toString() {
        return "shard 7"; // CAUSE: shard 7 -> shard 8
    }

    int weight() { // NOT
        return 1; // EDIT: 1 -> 2
    }
}

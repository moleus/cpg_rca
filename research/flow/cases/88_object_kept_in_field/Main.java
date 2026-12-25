import java.util.ArrayList;
import java.util.List;

public class Main {
    public static void main(String[] args) {
        List<String> events = new ArrayList<>();
        Recorder recorder = new Recorder(events);
        recorder.record();
        recorder.beat();
        System.out.println("events=" + events); // LOG
    }
}

class Recorder {
    private final List<String> sink;
    private int beats;

    Recorder(List<String> sink) {
        this.sink = sink;
    }

    void record() {
        sink.add("start"); // CAUSE: "start" -> "stop"
    }

    void beat() { // NOT
        beats++; // EDIT: beats++ -> beats--
    }
}
